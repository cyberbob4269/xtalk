# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for xAI Dictation (standalone Windows bar).
# Build from repo root:  pyinstaller tools/xai-dictation/packaging/xai_dictation.spec

import sys
from pathlib import Path

SPEC_DIR = Path(SPECPATH).resolve()
TOOL = SPEC_DIR.parent
ROOT = TOOL.parents[1]  # repo root (xtalk)

block_cipher = None

datas = [
    (str(TOOL / "assets"), "assets"),
]
# Bundle STT + TTS key helpers from vera-home src (minimal surface).
hiddenimports = [
    "src.xai_stt",
    "src.xai_stt_stream",
    "src.xai_tts",
    "src.stt_routing",
    "PIL._tkinter_finder",
    "pystray._win32",
    "websockets",
    "websockets.asyncio",
    "websockets.asyncio.client",
]

a = Analysis(
    [str(TOOL / "dictation_bar.py")],
    pathex=[str(ROOT), str(TOOL)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "numpy.tests", "pytest"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="xtalk",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
