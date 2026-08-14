"""Dictation app config — keys in Windows User env only; prefs in AppData (no secrets)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_NAME = "xTalk"
LEGACY_APP_NAME = "xAI-Dictation"
PROVIDER_ENV = "DICTATION_PROVIDER"
PREFS_NAME = "prefs.json"
STT_PROXY_URL_ENV = "XTALK_STT_PROXY_URL"
DEFAULT_STT_PROXY_BASE = "https://stt.netwrxsolutions.com"


def resolve_config_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        path = Path(base) / APP_NAME
        legacy = Path(base) / LEGACY_APP_NAME
        # One-time migrate prefs from old folder name if present.
        if not path.is_dir() and legacy.is_dir():
            try:
                path.mkdir(parents=True, exist_ok=True)
                legacy_prefs = legacy / PREFS_NAME
                if legacy_prefs.is_file() and not (path / PREFS_NAME).is_file():
                    (path / PREFS_NAME).write_bytes(legacy_prefs.read_bytes())
            except OSError:
                path = legacy if legacy.is_dir() else path
    else:
        path = Path.home() / ".config" / APP_NAME.lower()
    path.mkdir(parents=True, exist_ok=True)
    return path


def prefs_path() -> Path:
    return resolve_config_dir() / PREFS_NAME


def load_prefs() -> dict:
    path = prefs_path()
    if not path.is_file():
        return {
            "start_with_windows": True,
            "language": "en",
            "provider": "xai",
            "timeout_sec": 50,
            "accent_profile": "scottish",
            "live_commit_ms": 600,
            # False = classic: record → STT → paste once at end (no live typing).
            # True = live: type only locked xAI finals (is_final / speech_final).
            "live_typing": False,
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_prefs(prefs: dict) -> None:
    path = prefs_path()
    # Never persist API keys in prefs.
    clean = {k: v for k, v in prefs.items() if "key" not in k.lower() and "secret" not in k.lower()}
    path.write_text(json.dumps(clean, indent=2), encoding="utf-8")


def get_user_env(name: str) -> str:
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
                val, _ = winreg.QueryValueEx(key, name)
                return str(val).strip()
        except OSError:
            pass
    return (os.environ.get(name) or "").strip()


def set_user_env(name: str, value: str) -> None:
    """Persist to Windows User environment + current process. Never logs the value."""
    value = (value or "").strip()
    os.environ[name] = value
    if sys.platform != "win32":
        return
    import ctypes
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, r"Environment", 0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_EXPAND_SZ if "%" in value else winreg.REG_SZ, value)

    # Broadcast so new processes can see it (Explorer may need restart for shortcuts).
    HWND_BROADCAST = 0xFFFF
    WM_SETTINGCHANGE = 0x001A
    SMTO_ABORTIFHUNG = 0x0002
    result = ctypes.c_long()
    ctypes.windll.user32.SendMessageTimeoutW(
        HWND_BROADCAST,
        WM_SETTINGCHANGE,
        0,
        "Environment",
        SMTO_ABORTIFHUNG,
        5000,
        ctypes.byref(result),
    )


def clear_user_env(name: str) -> None:
    os.environ.pop(name, None)
    if sys.platform != "win32":
        return
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Environment", 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, name)
    except OSError:
        pass


def get_active_provider_id() -> str:
    prefs = load_prefs()
    return (get_user_env(PROVIDER_ENV) or prefs.get("provider") or "xai").strip().lower()


def set_active_provider_id(provider_id: str) -> None:
    provider_id = provider_id.strip().lower()
    set_user_env(PROVIDER_ENV, provider_id)
    prefs = load_prefs()
    prefs["provider"] = provider_id
    save_prefs(prefs)


def resolve_api_key_for_provider(provider_id: str | None = None, *, env_var: str | None = None) -> str:
    """Buyer key from User env / process env. Dev-only: optional project .env fallback when not frozen."""
    if env_var is None:
        from providers import get_provider

        env_var = get_provider(provider_id or get_active_provider_id()).env_var
    key = get_user_env(env_var) or (os.environ.get(env_var) or "").strip()
    # Stale Windows User OAuth tokens are often 800+ chars; real xAI API keys are short.
    if env_var == "XAI_API_KEY" and len(key) > 256:
        key = ""
    if key:
        return key
    # Developer convenience when running from the Vera@Home checkout — never for frozen Setup.exe.
    if getattr(sys, "frozen", False):
        return ""
    try:
        from src.xai_tts import _resolve_xai_api_key

        if env_var == "XAI_API_KEY":
            return (_resolve_xai_api_key() or "").strip()
    except Exception:
        pass
    return ""


def get_stt_proxy_base_url() -> str:
    """Hosted STT proxy origin (no trailing slash)."""
    from src.stt_routing import get_stt_proxy_base_url as _proxy_base

    return _proxy_base()


def has_configured_key(provider_id: str | None = None) -> bool:
    """True when the user saved a BYOK key (hosted speech does not count)."""
    from providers import get_provider

    pid = provider_id or get_active_provider_id()
    p = get_provider(pid)
    if not p.enabled:
        return False
    return bool(resolve_api_key_for_provider(pid, env_var=p.env_var))


def speech_is_available(provider_id: str | None = None) -> bool:
    """True when STT can run: BYOK key or hosted proxy URL."""
    from providers import get_provider

    pid = provider_id or get_active_provider_id()
    p = get_provider(pid)
    if not p.enabled:
        return False
    if resolve_api_key_for_provider(pid, env_var=p.env_var):
        return True
    return bool(get_stt_proxy_base_url())


def startup_shortcut_path() -> Path:
    if sys.platform != "win32":
        return Path.home() / f"{APP_NAME}.lnk"
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / f"{APP_NAME}.lnk"


def set_start_with_windows(enabled: bool, target_exe: Path | None = None) -> None:
    """Create or remove Startup folder shortcut. Prefs updated; no secrets."""
    import subprocess

    prefs = load_prefs()
    prefs["start_with_windows"] = bool(enabled)
    save_prefs(prefs)
    if sys.platform != "win32":
        return
    link = startup_shortcut_path()
    cmd_fallback = link.with_suffix(".cmd")
    if not enabled:
        for p in (link, cmd_fallback):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        return
    if target_exe is None:
        # Prefer installed app so Startup never spawns a second pythonw source copy.
        installed = Path(os.environ.get("LOCALAPPDATA") or "") / "xTalk" / "xtalk.exe"
        if installed.is_file():
            target_exe = installed
        else:
            target_exe = Path(sys.executable)
    work_dir = str(target_exe.parent)
    if getattr(sys, "frozen", False) or target_exe.name.lower() == "xtalk.exe":
        target = str(target_exe)
        args = ""
    else:
        script = Path(__file__).resolve().parent / "dictation_bar.py"
        target = str(sys.executable)
        args = str(script)
        work_dir = str(script.parent)
    # Prefer .lnk via PowerShell COM (no pywin32 dependency).
    ps = (
        f"$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{link}'); "
        f"$s.TargetPath = '{target}'; "
        f"$s.Arguments = '{args}'; "
        f"$s.WorkingDirectory = '{work_dir}'; "
        f"$s.WindowStyle = 7; "
        f"$s.Description = 'xTalk'; "
        f"$s.Save()"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            check=True,
            capture_output=True,
            timeout=15,
        )
    except Exception:
        if getattr(sys, "frozen", False):
            cmd_fallback.write_text(f'@start "" "{target}"\n', encoding="utf-8")
        else:
            cmd_fallback.write_text(f'@start "" "{target}" "{args}"\n', encoding="utf-8")
