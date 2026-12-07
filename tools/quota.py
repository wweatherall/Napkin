"""The one quota reader (H348, T174): how much of each agent's 5-hour and weekly quota is left.

quota_left(agent, now[, resets]) -> {bucket: fraction left}, filling resets with {bucket: epoch seconds it resets}.
job.py (the hopper's routing, `job.py quota`) calls it; comitatus/09_Tools/MEASURE_TOKEN_USE.py can import it by path.
Sources: the agy-usage, claude-usage and codex-usage monitors' history.jsonl (last line); Codex falls back to its
session rollouts when codex-usage's history is older than the freshness limit (hopper_settings.toml, as Gemini's).
Fails open: anything unreadable is {} (unknown).
"""
import glob
import json
import os


def _fresh_seconds():
    import hopper_settings       # here, not at the top: job.py also runs alone in the tests' small fixture repos
    return hopper_settings.load()["quota"]["gemini_fresh_minutes"] * 60


def _live_codex(now, resets):
    """Codex's buckets from codex-usage's newest history line if fresh, else {}."""
    base = os.environ.get("CODEX_USAGE_DIR", "/Users/Will/Sites/codex-usage")
    if not base:
        return {}
    try:
        row = json.loads(last_line(os.path.join(base, "history.jsonl")))
        if now - row["ts"] / 1000.0 > _fresh_seconds():
            return {}
        out = {k: float(v) for k, v in row["buckets"].items() if k in ("codex-5h", "codex-weekly")}
        ends = row.get("resets", {})
        resets.update({k: ends[k] / 1000.0 for k in out if k in ends})
        return out
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {}


def last_line(path, needle=None):
    """The last line of a file (the last holding needle, if given), reading only its end."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - 262144))
        lines = f.read().decode("utf-8", "replace").strip().splitlines()
    lines = [l for l in lines if needle is None or needle in l]
    return lines[-1]


def quota_left(agent, now, resets=None):
    """{bucket: fraction left} from the agent's newest still-valid sample, or {} when unknown (fail open).
    resets: a dict to fill with {bucket: time it resets}, where the sample says."""
    resets = {} if resets is None else resets
    try:
        if agent == "gemini":
            base = os.environ.get("AGY_USAGE_DIR", "/Users/Will/Sites/agy-usage-monitor")
            if not base:
                return {}
            row = json.loads(last_line(os.path.join(base, "history.jsonl")))
            if now - row["ts"] / 1000.0 > _fresh_seconds():
                return {}
            return {k: float(v) for k, v in row["buckets"].items() if k in ("gemini-5h", "gemini-weekly")}
        if agent == "claude":
            base = os.environ.get("CLAUDE_QUOTA_DIR", "/Users/Will/Sites/claude-usage")
            if not base:
                return {}
            row = json.loads(last_line(os.path.join(base, "history.jsonl")))
            ends = row.get("resets", {})
            left = {k: float(v) for k, v in row["buckets"].items()
                    if k in ("claude-5h", "claude-7d") and now * 1000 < ends.get(k, 0)}     # valid until it resets
            resets.update({k: ends[k] / 1000.0 for k in left})
            return left
        if agent == "codex":
            live = _live_codex(now, resets)
            if live:
                return live
            base = os.environ.get("CODEX_SESSIONS_DIR", os.path.expanduser("~/.codex/sessions"))
            if not base:
                return {}
            files = glob.glob(os.path.join(base, "*", "*", "*", "rollout-*.jsonl"))
            if not files:
                return {}
            files.sort(key=os.path.getmtime, reverse=True)
            row = json.loads(last_line(files[0], '"rate_limits"'))
            limits = row["payload"]["rate_limits"]
            out = {}
            for slot, key in (("primary", "codex-5h"), ("secondary", "codex-weekly")):
                w = limits.get(slot) or {}
                if isinstance(w.get("used_percent"), (int, float)) and now < w.get("resets_at", 0):
                    out[key] = 1 - w["used_percent"] / 100.0
                    resets[key] = w["resets_at"]
                elif w.get("resets_at") and now >= w["resets_at"]:
                    out[key] = 1.0      # the newest sample's window has passed: Codex is fresh until it writes again
            credits = limits.get("credits") or {}
            if not out and credits.get("has_credits") is False and not credits.get("unlimited"):
                # Out of usage: Codex then writes no windows, only has_credits false. Read as 0 left until the
                # window that ran out resets, from the newest earlier sample that has windows, not as unknown
                # (fail open: the hopper would launch Codex into "usage limit" every few hours). Failed launches
                # write more window-less samples, so look past them, back up to a week (the weekly window). The
                # weekly window ran out if it was nearly used (>= 90%) and resets later; else the 5-hour one.
                # A reset already passed, or no sample with windows, means Codex may have usage again: unknown.
                windows = None
                for f in files[1:200]:
                    if os.path.getmtime(f) < now - 7 * 86400:
                        break
                    try:
                        with open(f, "rb") as fh:
                            fh.seek(max(0, os.path.getsize(f) - 262144))
                            tail = fh.read().decode("utf-8", "replace").splitlines()
                    except OSError:
                        continue
                    for line in reversed(tail):
                        if '"resets_at"' not in line:
                            continue
                        try:
                            lim = json.loads(line)["payload"]["rate_limits"]
                        except (ValueError, KeyError, TypeError, AttributeError):
                            continue
                        if (lim.get("primary") or {}).get("resets_at") or (lim.get("secondary") or {}).get("resets_at"):
                            windows = lim
                            break
                    if windows:
                        break
                if windows:
                    weekly, five = windows.get("secondary") or {}, windows.get("primary") or {}
                    if weekly.get("resets_at", 0) > now and (weekly.get("used_percent") or 0) >= 90:
                        out["codex-weekly"], resets["codex-weekly"] = 0.0, weekly["resets_at"]
                    elif five.get("resets_at", 0) > now:
                        out["codex-5h"], resets["codex-5h"] = 0.0, five["resets_at"]
            return out
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {}
    return {}
