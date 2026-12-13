#!/usr/bin/env python3
"""Extract per-turn timestamped token usage across ALL local sessions (jobs + non-jobs)
within the quota-history date window, keeping fresh_in, cache_write, cache_read, and out apart.

Reads (read-only):
  - ~/.claude/projects/**/*.jsonl
  - ~/.codex/sessions/**/rollout-*.jsonl and ~/.codex/archived_sessions/**/rollout-*.jsonl
  - ~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl

Writes:
  - probes/H554-quota-burn/turns_all_sessions.json
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import pathlib
import sys
from collections import Counter, defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent

# Quota histories begin 2026-12-04 21:00 UTC (ts=1796418001.350).
# Start scanning 2 hours earlier so we catch any session active at the start boundary.
WINDOW_START_TS = 1796410800.0  # 2026-12-04 19:00 UTC


def _load_h549_extract():
    path = REPO_ROOT / "probes/H549-token-burn-proxy/extract_tokens.py"
    spec = importlib.util.spec_from_file_location("h549_extract_tokens", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["h549_extract_tokens"] = mod
    spec.loader.exec_module(mod)
    return mod


h549_tok = _load_h549_extract()
parse_ts = h549_tok.parse_ts
normalize_model = h549_tok.normalize_model


def extract_claude_turns(min_ts: float = WINDOW_START_TS) -> tuple[list[dict], dict]:
    """Extract per-request turns from all Claude transcripts (including subagents/sidechains)."""
    home = pathlib.Path.home()
    root = home / ".claude" / "projects"
    if not root.exists():
        return [], {}

    # Deduplicate across files by requestId / message.id (in case a subagent or resumed log repeats a request)
    reqs: dict[str, dict] = {}
    files_scanned = 0
    files_with_turns = 0

    for p in sorted(root.rglob("*.jsonl")):
        try:
            if p.stat().st_mtime < min_ts - 86400:
                continue
        except OSError:
            continue
        files_scanned += 1
        sid = p.stem
        had = False
        try:
            with p.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if '"assistant"' not in line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if row.get("type") != "assistant":
                        continue
                    when = parse_ts(row.get("timestamp"))
                    if when is None or when < min_ts:
                        continue
                    msg = row.get("message") or {}
                    if not isinstance(msg, dict):
                        continue
                    usage = msg.get("usage") or {}
                    if not usage:
                        continue
                    rid = msg.get("id") or row.get("requestId")
                    if not rid:
                        continue
                    had = True
                    prev = reqs.get(rid)
                    if prev is None:
                        prev = {
                            "ts": when,
                            "provider": "claude",
                            "model_raw": msg.get("model") or "unknown",
                            "model": normalize_model(msg.get("model"), "claude"),
                            "session": sid,
                            "fresh_in": 0,
                            "cache_write": 0,
                            "cache_read": 0,
                            "out": 0,
                        }
                    else:
                        # Use the latest timestamp (completion time, when quota is debited)
                        if when > prev["ts"]:
                            prev["ts"] = when
                        if msg.get("model") and prev["model"] == "unknown":
                            prev["model_raw"] = msg["model"]
                            prev["model"] = normalize_model(msg["model"], "claude")
                    prev["fresh_in"] = max(prev["fresh_in"], int(usage.get("input_tokens") or 0))
                    prev["cache_write"] = max(
                        prev["cache_write"], int(usage.get("cache_creation_input_tokens") or 0)
                    )
                    prev["cache_read"] = max(
                        prev["cache_read"], int(usage.get("cache_read_input_tokens") or 0)
                    )
                    prev["out"] = max(prev["out"], int(usage.get("output_tokens") or 0))
                    reqs[rid] = prev
        except OSError:
            continue
        if had:
            files_with_turns += 1

    turns = sorted(reqs.values(), key=lambda r: r["ts"])
    return turns, {"files_scanned": files_scanned, "files_with_turns": files_with_turns}


def extract_codex_turns(min_ts: float = WINDOW_START_TS) -> tuple[list[dict], dict]:
    """Extract per-turn token deltas from all Codex rollouts (sessions + archived_sessions)."""
    home = pathlib.Path.home()
    roots = [
        pathlib.Path(os.environ.get("CODEX_SESSIONS_DIR", home / ".codex" / "sessions")).expanduser(),
        home / ".codex" / "archived_sessions",
    ]
    turns: list[dict] = []
    seen_sids: set[str] = set()
    files_scanned = 0
    files_with_turns = 0

    for root in roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("rollout-*.jsonl")):
            try:
                if p.stat().st_mtime < min_ts - 86400:
                    continue
            except OSError:
                continue
            parts = p.stem.split("-")
            sid = "-".join(parts[-5:]) if len(parts) >= 5 else p.stem
            if sid in seen_sids:
                continue
            seen_sids.add(sid)
            files_scanned += 1

            prev_total = -1
            prev_in = prev_cached = prev_cw = prev_out = prev_reason = 0
            cur_model_raw = None
            had = False
            try:
                with p.open(encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        try:
                            row = json.loads(line)
                        except ValueError:
                            continue
                        kind = row.get("type")
                        payload = row.get("payload") or {}
                        if kind in ("session_meta", "turn_context"):
                            if payload.get("model"):
                                cur_model_raw = payload["model"]
                            continue
                        if kind != "event_msg" or payload.get("type") != "token_count":
                            continue
                        info = payload.get("info") or {}
                        tot = info.get("total_token_usage")
                        if not tot:
                            continue
                        cur_total = int(tot.get("total_tokens") or 0)
                        if cur_total == prev_total:
                            continue
                        cur_in = int(tot.get("input_tokens") or 0)
                        cur_cached = int(tot.get("cached_input_tokens") or 0)
                        cur_cw = int(tot.get("cache_write_input_tokens") or 0)
                        cur_out = int(tot.get("output_tokens") or 0)
                        cur_reason = int(tot.get("reasoning_output_tokens") or 0)
                        if cur_total >= prev_total and prev_total >= 0:
                            d_in = max(0, cur_in - prev_in)
                            d_cached = max(0, cur_cached - prev_cached)
                            d_cw = max(0, cur_cw - prev_cw)
                            d_out = max(0, cur_out - prev_out)
                            d_reason = max(0, cur_reason - prev_reason)
                        else:
                            d_in, d_cached, d_cw, d_out, d_reason = (
                                cur_in,
                                cur_cached,
                                cur_cw,
                                cur_out,
                                cur_reason,
                            )
                        prev_total = cur_total
                        prev_in, prev_cached, prev_cw, prev_out, prev_reason = (
                            cur_in,
                            cur_cached,
                            cur_cw,
                            cur_out,
                            cur_reason,
                        )
                        when = parse_ts(row.get("timestamp"))
                        if when is None or when < min_ts:
                            continue
                        if (d_in + d_out) <= 0:
                            continue
                        had = True
                        turns.append(
                            {
                                "ts": when,
                                "provider": "codex",
                                "model_raw": cur_model_raw or "unknown",
                                "model": normalize_model(cur_model_raw, "codex"),
                                "session": sid,
                                "fresh_in": max(0, d_in - d_cached),
                                "cache_write": d_cw,
                                "cache_read": d_cached,
                                "out": d_out,
                                "reasoning_out": d_reason,
                            }
                        )
            except OSError:
                continue
            if had:
                files_with_turns += 1

    turns.sort(key=lambda r: r["ts"])
    return turns, {"files_scanned": files_scanned, "files_with_turns": files_with_turns}


def extract_gemini_turns(min_ts: float = WINDOW_START_TS) -> tuple[list[dict], dict]:
    """Extract per-turn PLANNER_RESPONSE records from all Gemini brain transcripts."""
    home = pathlib.Path.home()
    root = pathlib.Path(
        os.environ.get("AGY_BRAIN_DIR", home / ".gemini" / "antigravity-cli" / "brain")
    ).expanduser()
    if not root.exists():
        return [], {}

    turns: list[dict] = []
    files_scanned = 0
    files_with_turns = 0

    for p in sorted(root.glob("*/.system_generated/logs/transcript.jsonl")):
        try:
            if p.stat().st_mtime < min_ts - 86400:
                continue
        except OSError:
            continue
        files_scanned += 1
        sid = p.parent.parent.parent.name
        had = False
        try:
            with p.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if "PLANNER_RESPONSE" not in line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if row.get("type") != "PLANNER_RESPONSE":
                        continue
                    when = parse_ts(row.get("created_at") or row.get("timestamp"))
                    if when is None or when < min_ts:
                        continue
                    fresh = int(row.get("input_tokens") or 0)
                    cache_r = int(row.get("cache_read_tokens") or 0)
                    out_t = int(row.get("output_tokens") or 0)
                    if (fresh + cache_r + out_t) <= 0:
                        continue
                    had = True
                    mraw = row.get("model") or "unknown"
                    turns.append(
                        {
                            "ts": when,
                            "provider": "gemini",
                            "model_raw": mraw,
                            "model": normalize_model(mraw, "gemini"),
                            "session": sid,
                            "fresh_in": fresh,
                            "cache_write": 0,
                            "cache_read": cache_r,
                            "out": out_t,
                        }
                    )
        except OSError:
            continue
        if had:
            files_with_turns += 1

    turns.sort(key=lambda r: r["ts"])
    return turns, {"files_scanned": files_scanned, "files_with_turns": files_with_turns}


def main() -> None:
    c_turns, c_meta = extract_claude_turns()
    x_turns, x_meta = extract_codex_turns()
    g_turns, g_meta = extract_gemini_turns()

    all_by_prov = {"claude": c_turns, "codex": x_turns, "gemini": g_turns}
    meta_by_prov = {"claude": c_meta, "codex": x_meta, "gemini": g_meta}

    print("=== All-session per-turn extraction (>= 2026-12-04 19:00 UTC) ===")
    summary = {}
    for prov in ("claude", "codex", "gemini"):
        ts_list = all_by_prov[prov]
        by_model = defaultdict(lambda: Counter())
        for t in ts_list:
            m = t["model"]
            by_model[m]["turns"] += 1
            by_model[m]["fresh_in"] += t["fresh_in"]
            by_model[m]["cache_write"] += t["cache_write"]
            by_model[m]["cache_read"] += t["cache_read"]
            by_model[m]["out"] += t["out"]
        sess_n = len({t["session"] for t in ts_list})
        print(
            f"\n{prov.upper()}: {len(ts_list)} turns across {sess_n} sessions "
            f"(scanned {meta_by_prov[prov]['files_scanned']} files)"
        )
        for m, c in sorted(by_model.items(), key=lambda kv: -kv[1]["turns"]):
            print(
                f"  {m:18s}: turns={c['turns']:6d}  "
                f"fresh={c['fresh_in']/1e6:7.2f}M  cw={c['cache_write']/1e6:7.2f}M  "
                f"cr={c['cache_read']/1e6:8.2f}M  out={c['out']/1e6:6.2f}M"
            )
        summary[prov] = {
            "meta": meta_by_prov[prov],
            "sessions": sess_n,
            "turns": len(ts_list),
            "by_model": {m: dict(c) for m, c in by_model.items()},
        }

    out_path = PROBE_DIR / "turns_all_sessions.json"
    out_path.write_text(
        json.dumps({"window_start_ts": WINDOW_START_TS, "summary": summary, "turns": all_by_prov}),
        encoding="utf-8",
    )
    print(f"\nWrote {out_path.relative_to(REPO_ROOT)} ({out_path.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
