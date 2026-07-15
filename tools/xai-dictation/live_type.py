"""Append-only live dictation planning (no backspaces, no repeat pastes)."""

from __future__ import annotations


def _lcp_len(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def is_near_revision(prev: str, core: str) -> bool:
    """
    True when ``core`` looks like a rewrite of ``prev``, not a brand-new sentence.

    Runtime evidence: after is_final, xAI often re-sends a near-identical line
    (bowl→box, "I said that twice"→"Said that twice"). Treating those as new_utt
    retypes the whole phrase.
    """
    if not prev or not core:
        return False
    if prev == core:
        return True
    pl, cl = prev.lower(), core.lower()
    if _lcp_len(pl, cl) >= 8:
        return True
    pw, cw = pl.split(), cl.split()
    if not pw or not cw:
        return False
    if pw[0] == cw[0]:
        return True
    shared = set(pw) & set(cw)
    union = set(pw) | set(cw)
    if len(shared) >= 2 and (len(shared) / max(len(union), 1)) >= 0.5:
        return True
    if len(pw) >= 2 and " ".join(pw[1:]) == cl:
        return True
    if len(cw) >= 2 and " ".join(cw[1:]) == pl:
        return True
    return False


def is_cumulative_restatement(prev_utterance: str, typed_session: str, core: str) -> bool:
    """True when core restates already-typed live text (e.g. transcript.done blob)."""
    if not core:
        return False
    cl = core.lower()
    if prev_utterance and len(core) > len(prev_utterance) + 8:
        if prev_utterance.lower() in cl:
            return True
    if typed_session and len(core) >= max(40, len(typed_session) - 5):
        ts = typed_session.lower().strip()
        if len(ts) >= 12 and ts[: min(40, len(ts))] in cl:
            return True
        if len(ts) >= 16 and ts[-min(32, len(ts)) :] in cl:
            return True
    return False


def stable_commit_text(core: str, *, locked: bool) -> str:
    """
    For interim updates, only expose text through the last complete word.
    Locked / final events may commit the full string (including a trailing partial word).
    """
    if not core:
        return ""
    if locked:
        return core
    if " " not in core:
        # Single unfinished token — wait unless reasonably long.
        return core if len(core) >= 12 else ""
    return core.rsplit(" ", 1)[0]


def plan_live_append(
    *,
    prev_utterance: str,
    typed_session: str,
    core: str,
    utterance_finalized: bool,
) -> tuple[str, str, str]:
    """
    Decide what to type next for a streaming partial.

    Returns (delta_to_type, new_prev_utterance, action) where action is one of:
    first | extend | ignore_shrink | ignore_revise | new_utt | noop

    Live typing is the only insert path — never retype cumulative / near-rewrites.
    """
    if not core:
        return "", prev_utterance, "noop"
    if core == prev_utterance:
        return "", prev_utterance, "noop"
    if not prev_utterance:
        # Debounce tiny first fragments ("Oh", "Im", "What") — STT usually rewrites them.
        if len(core) < 8:
            return "", "", "noop"
        return core, core, "first"
    if core.startswith(prev_utterance):
        return core[len(prev_utterance) :], core, "extend"
    if prev_utterance.startswith(core):
        return "", prev_utterance, "ignore_shrink"
    if is_cumulative_restatement(prev_utterance, typed_session, core):
        return "", prev_utterance, "ignore_revise"
    if is_near_revision(prev_utterance, core):
        return "", prev_utterance, "ignore_revise"
    if utterance_finalized:
        if len(core) < 8:
            return "", prev_utterance, "noop"
        delta = (" " if typed_session else "") + core
        return delta, core, "new_utt"
    return "", prev_utterance, "ignore_revise"
