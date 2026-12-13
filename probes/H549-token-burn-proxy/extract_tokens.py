#!/usr/bin/env python3
"""Extract per-job token usage (in, out, cached-read, turns) across all attempts/resumes.

Reads (read-only):
  - docs/metrics/jobs.jsonl
  - .git/napkin-usage.jsonl
  - .git/napkin-job-attempts.jsonl
  - tests/reading_cost.json
  - local Claude, Codex, and Gemini transcripts on disk

Writes:
  - probes/H549-token-burn-proxy/tokens_per_job.json
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import subprocess
import sys
from collections import Counter, defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent


def common_git_dir() -> pathlib.Path:
    out = subprocess.check_output(
        ["git", "rev-parse", "--git-common-dir"], cwd=REPO_ROOT, text=True
    ).strip()
    p = pathlib.Path(out)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


def parse_ts(val) -> float | None:
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str) and val:
        try:
            return dt.datetime.fromisoformat(val.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def normalize_model(raw: str | None, agent: str | None) -> str:
    if not raw:
        return "unknown"
    s = raw.strip().lower()
    if "opus" in s:
        return "opus"
    if "sonnet" in s:
        return "sonnet"
    if "haiku" in s:
        return "haiku"
    if "sol" in s:
        return "sol"
    if "astra" in s:
        return "astra"
    if "codex-auto-review" in s:
        return "codex-auto-review"
    if "hydrogen" in s:
        return "hydrogen"
    if "neon" in s:
        return "neon"
    if "gpt-5" in s or "o3" in s or "codex" in s:
        return s
    return s


def index_transcripts() -> tuple[dict[str, pathlib.Path], dict[str, pathlib.Path], pathlib.Path]:
    home = pathlib.Path.home()
    claude_idx: dict[str, pathlib.Path] = {}
    claude_root = home / ".claude" / "projects"
    if claude_root.exists():
        for p in claude_root.glob("*/*.jsonl"):
            claude_idx[p.stem] = p

    codex_idx: dict[str, pathlib.Path] = {}
    codex_root = pathlib.Path(os.environ.get("CODEX_SESSIONS_DIR", home / ".codex" / "sessions")).expanduser()
    if codex_root.exists():
        for p in codex_root.rglob("rollout-*.jsonl"):
            parts = p.stem.split("-")
            if len(parts) >= 5:
                codex_idx["-".join(parts[-5:])] = p

    gemini_root = pathlib.Path(
        os.environ.get("AGY_BRAIN_DIR", home / ".gemini" / "antigravity-cli" / "brain")
    ).expanduser()
    return claude_idx, codex_idx, gemini_root


def parse_claude_transcript(
    path: pathlib.Path, start_ts: float | None = None, end_ts: float | None = None
) -> dict | None:
    reqs: dict[str, dict] = {}
    models: Counter[str] = Counter()
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("isSidechain") or row.get("type") != "assistant":
                    continue
                when = parse_ts(row.get("timestamp"))
                if start_ts is not None and when is not None and when < start_ts - 5:
                    continue
                if end_ts is not None and when is not None and when > end_ts + 5:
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
                if msg.get("model"):
                    models[msg["model"]] += 1
                prev = reqs.get(rid, {})
                for k in (
                    "input_tokens",
                    "output_tokens",
                    "cache_read_input_tokens",
                    "cache_creation_input_tokens",
                ):
                    v = usage.get(k)
                    if v is not None:
                        prev[k] = max(prev.get(k, 0), int(v))
                reqs[rid] = prev
    except OSError:
        return None
    if not reqs:
        return None
    raw_in = sum(v.get("input_tokens", 0) for v in reqs.values())
    cache_create = sum(v.get("cache_creation_input_tokens", 0) for v in reqs.values())
    cache_read = sum(v.get("cache_read_input_tokens", 0) for v in reqs.values())
    out_tok = sum(v.get("output_tokens", 0) for v in reqs.values())
    tokens_in = raw_in + cache_create + cache_read
    return {
        "tokens_in": tokens_in,
        "tokens_in_uncached": raw_in + cache_create,
        "cached_read_tokens": cache_read,
        "cache_creation_tokens": cache_create,
        "tokens_out": out_tok,
        "tokens_total": tokens_in + out_tok,
        "turns": len(reqs),
        "turns_usable": True,
        "model_raw": models.most_common(1)[0][0] if models else None,
        "source": "claude_transcript",
    }


def parse_gemini_transcript(
    path: pathlib.Path, start_ts: float | None = None, end_ts: float | None = None
) -> dict | None:
    raw_in = cache_read = out_tok = turns = 0
    models: Counter[str] = Counter()
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") != "PLANNER_RESPONSE":
                    continue
                when = parse_ts(row.get("created_at") or row.get("timestamp"))
                if start_ts is not None and when is not None and when < start_ts - 5:
                    continue
                if end_ts is not None and when is not None and when > end_ts + 5:
                    continue
                turns += 1
                raw_in += int(row.get("input_tokens") or 0)
                cache_read += int(row.get("cache_read_tokens") or 0)
                out_tok += int(row.get("output_tokens") or 0)
                if row.get("model"):
                    models[row["model"]] += 1
    except OSError:
        return None
    if turns == 0 or (raw_in + cache_read + out_tok) == 0:
        return None
    tokens_in = raw_in + cache_read
    return {
        "tokens_in": tokens_in,
        "tokens_in_uncached": raw_in,
        "cached_read_tokens": cache_read,
        "cache_creation_tokens": 0,
        "tokens_out": out_tok,
        "tokens_total": tokens_in + out_tok,
        "turns": turns,
        "turns_usable": True,
        "model_raw": models.most_common(1)[0][0] if models else None,
        "source": "gemini_transcript",
    }


def parse_codex_transcript(
    path: pathlib.Path, start_ts: float | None = None, end_ts: float | None = None
) -> dict | None:
    """Parse Codex rollout using ONLY event_msg/token_count to avoid double-counting with token_usage_record."""
    tokens_in = cached_read = tokens_out = reasoning_out = turns = 0
    prev_tot_in = prev_tot_cached = prev_tot_out = prev_tot_reason = 0
    prev_total = -1
    models: Counter[str] = Counter()
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                kind = row.get("type")
                payload = row.get("payload") or {}
                if kind in ("session_meta", "turn_context"):
                    if payload.get("model"):
                        models[payload["model"]] += 1
                    continue
                if kind != "event_msg" or payload.get("type") != "token_count":
                    continue
                when = parse_ts(row.get("timestamp"))
                if start_ts is not None and when is not None and when < start_ts - 5:
                    continue
                if end_ts is not None and when is not None and when > end_ts + 5:
                    continue
                info = payload.get("info") or {}
                tot = info.get("total_token_usage")
                if not tot:
                    continue
                cur_total = int(tot.get("total_tokens") or 0)
                if cur_total == prev_total:
                    # Codex emits duplicate token_count events with identical cumulative totals
                    continue
                cur_in = int(tot.get("input_tokens") or 0)
                cur_cached = int(tot.get("cached_input_tokens") or 0)
                cur_out = int(tot.get("output_tokens") or 0)
                cur_reason = int(tot.get("reasoning_output_tokens") or 0)
                if cur_total >= prev_total and prev_total >= 0:
                    d_in = max(0, cur_in - prev_tot_in)
                    d_cached = max(0, cur_cached - prev_tot_cached)
                    d_out = max(0, cur_out - prev_tot_out)
                    d_reason = max(0, cur_reason - prev_tot_reason)
                else:
                    # Counter epoch reset (e.g. resumed/compacted rollout)
                    d_in, d_cached, d_out, d_reason = cur_in, cur_cached, cur_out, cur_reason
                tokens_in += d_in
                cached_read += d_cached
                tokens_out += d_out
                reasoning_out += d_reason
                turns += 1
                prev_total = cur_total
                prev_tot_in, prev_tot_cached, prev_tot_out, prev_tot_reason = (
                    cur_in,
                    cur_cached,
                    cur_out,
                    cur_reason,
                )
    except OSError:
        return None
    if turns == 0 or (tokens_in + tokens_out) == 0:
        return None
    return {
        "tokens_in": tokens_in,
        "tokens_in_uncached": max(0, tokens_in - cached_read),
        "cached_read_tokens": cached_read,
        "cache_creation_tokens": 0,
        "tokens_out": tokens_out,
        "reasoning_output_tokens": reasoning_out,
        "tokens_total": tokens_in + tokens_out,
        "turns": turns,
        "turns_usable": True,
        "model_raw": models.most_common(1)[0][0] if models else None,
        "source": "codex_transcript",
    }


def extract_all() -> dict:
    git_common = common_git_dir()
    jobs_rows = [
        json.loads(l)
        for l in (REPO_ROOT / "docs/metrics/jobs.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    rc_data = json.loads((REPO_ROOT / "tests/reading_cost.json").read_text(encoding="utf-8"))
    rc_by_job = {j["job"]: j for j in rc_data.get("jobs", [])}

    usage_rows = []
    usage_path = git_common / "napkin-usage.jsonl"
    if usage_path.exists():
        for l in usage_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if l.strip():
                try:
                    usage_rows.append(json.loads(l))
                except ValueError:
                    pass

    attempt_rows = []
    attempts_path = git_common / "napkin-job-attempts.jsonl"
    if attempts_path.exists():
        for l in attempts_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if l.strip():
                try:
                    attempt_rows.append(json.loads(l))
                except ValueError:
                    pass

    # Group usage rows by job and by (agent, session)
    usage_by_job: dict[str, list[dict]] = defaultdict(list)
    session_to_jobs: dict[tuple[str, str], set[str]] = defaultdict(set)
    usage_sm_by_sess: dict[tuple[str, str], dict] = {}
    usage_model_by_sess: dict[tuple[str, str], str] = {}
    event_priority = {"take": 0, "return": 1, "done": 2, "merge": 3, "backfill": 2}
    sm_prio: dict[tuple[str, str], tuple[int, float]] = {}

    for r in usage_rows:
        jid = r.get("job")
        ag = r.get("agent")
        sid = r.get("session")
        if jid:
            usage_by_job[jid].append(r)
        if ag and sid:
            if jid:
                session_to_jobs[(ag, sid)].add(jid)
            if r.get("model"):
                usage_model_by_sess[(ag, sid)] = r["model"]
            sm = r.get("session_metrics")
            if isinstance(sm, dict) and sm:
                prio = (event_priority.get(r.get("event", ""), 0), float(r.get("ts") or 0))
                if prio >= sm_prio.get((ag, sid), (-1, -1.0)):
                    sm_prio[(ag, sid)] = prio
                    usage_sm_by_sess[(ag, sid)] = sm

    attempts_by_job: dict[str, list[dict]] = defaultdict(list)
    for r in attempt_rows:
        jid = r.get("job")
        if jid:
            attempts_by_job[jid].append(r)
            if r.get("agent") and r.get("session"):
                session_to_jobs[(r["agent"], r["session"])].add(jid)

    for jid, rc in rc_by_job.items():
        for s in rc.get("sessions", []):
            if s.get("agent") and s.get("session"):
                session_to_jobs[(s["agent"], s["session"])].add(jid)

    claude_idx, codex_idx, gemini_root = index_transcripts()

    results = []
    audit_by_agent: dict[str, Counter] = defaultdict(Counter)

    for j in jobs_rows:
        jid = j["job"]
        # Collect all distinct (agent, session_id) for this job, with optional time bounds if shared
        sess_windows: dict[tuple[str, str], tuple[float | None, float | None]] = {}

        UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

        def is_real_sid(ag: str, sid: str) -> bool:
            if UUID_RE.match(sid):
                return True
            if (ag, sid) in usage_sm_by_sess:
                return True
            return False

        agents_with_rc_uuid = set()
        rc = rc_by_job.get(jid)
        if rc:
            for s in rc.get("sessions", []):
                ag, sid = s.get("agent"), s.get("session")
                if ag and sid:
                    sess_windows[(ag, sid)] = (s.get("started"), s.get("ended"))
                    if UUID_RE.match(sid):
                        agents_with_rc_uuid.add(ag)

        for r in usage_by_job.get(jid, []):
            ag, sid = r.get("agent"), r.get("session")
            if not ag or not sid or (ag, sid) in sess_windows:
                continue
            # Ignore old human-readable nicknames (e.g. 'gemini-neon') when reading_cost already resolved the real UUID
            if not is_real_sid(ag, sid) and ag in agents_with_rc_uuid:
                continue
            sess_windows[(ag, sid)] = (r.get("taken"), r.get("done") or r.get("merged"))

        for r in attempts_by_job.get(jid, []):
            ag, sid = r.get("agent"), r.get("session")
            if not ag or not sid or (ag, sid) in sess_windows:
                continue
            if not is_real_sid(ag, sid) and ag in agents_with_rc_uuid:
                continue
            sess_windows[(ag, sid)] = (r.get("started"), r.get("ended"))

        # Determine primary agent
        agent = j.get("agent")
        if not agent and rc and rc.get("agent"):
            agent = rc["agent"]
        if not agent and sess_windows:
            agent = Counter(ag for ag, _ in sess_windows).most_common(1)[0][0]
        if not agent:
            agent = "unknown"

        # Parse each session
        sess_metrics = []
        missing_sessions = 0
        sources_used = set()
        models_seen = []

        for (sag, sid), (st, en) in sorted(sess_windows.items()):
            shared = len(session_to_jobs.get((sag, sid), set())) > 1
            win_start, win_end = (st, en) if shared else (None, None)

            m = None
            if sag == "claude":
                p = claude_idx.get(sid)
                if not p:
                    sm = usage_sm_by_sess.get((sag, sid)) or {}
                    tp = sm.get("transcript_path")
                    if tp and pathlib.Path(tp).exists():
                        p = pathlib.Path(tp)
                if p:
                    m = parse_claude_transcript(p, win_start, win_end)
                # Note: do NOT fall back to napkin-usage.jsonl for Claude (only stores last-turn context)
            elif sag == "gemini":
                p = gemini_root / sid / ".system_generated" / "logs" / "transcript.jsonl"
                if not p.exists():
                    sm = usage_sm_by_sess.get((sag, sid)) or {}
                    tp = sm.get("transcript_path")
                    if tp and pathlib.Path(tp).exists():
                        p = pathlib.Path(tp)
                if p.exists():
                    m = parse_gemini_transcript(p, win_start, win_end)
                if m is None and not shared:
                    sm = usage_sm_by_sess.get((sag, sid))
                    if sm and (sm.get("input_tokens") or sm.get("cache_read_tokens")):
                        raw_in = int(sm.get("input_tokens") or 0)
                        cache_r = int(sm.get("cache_read_tokens") or 0)
                        out_t = int(sm.get("output_tokens") or 0)
                        m = {
                            "tokens_in": raw_in + cache_r,
                            "tokens_in_uncached": raw_in,
                            "cached_read_tokens": cache_r,
                            "cache_creation_tokens": 0,
                            "tokens_out": out_t,
                            "tokens_total": raw_in + cache_r + out_t,
                            "turns": int(sm.get("turns") or 0),
                            "turns_usable": bool(sm.get("turns")),
                            "model_raw": sm.get("model") or usage_model_by_sess.get((sag, sid)),
                            "source": "usage_jsonl_gemini",
                        }
            elif sag == "codex":
                p = codex_idx.get(sid)
                if p:
                    m = parse_codex_transcript(p, win_start, win_end)
                if m is None and not shared:
                    sm = usage_sm_by_sess.get((sag, sid))
                    if sm and sm.get("total_tokens"):
                        tin = int(sm.get("input_tokens") or 0)
                        c_in = int(sm.get("cached_input_tokens") or 0)
                        tout = int(sm.get("output_tokens") or 0)
                        m = {
                            "tokens_in": tin,
                            "tokens_in_uncached": max(0, tin - c_in),
                            "cached_read_tokens": c_in,
                            "cache_creation_tokens": 0,
                            "tokens_out": tout,
                            "reasoning_output_tokens": int(sm.get("reasoning_output_tokens") or 0),
                            "tokens_total": int(sm.get("total_tokens") or (tin + tout)),
                            "turns": None,  # napkin-usage stores user turns (1-2), not API turns
                            "turns_usable": False,
                            "model_raw": sm.get("model") or usage_model_by_sess.get((sag, sid)),
                            "source": "usage_jsonl_codex",
                        }

            if m is not None:
                sess_metrics.append(m)
                sources_used.add(m["source"])
                mr = m.get("model_raw") or usage_model_by_sess.get((sag, sid))
                if mr:
                    models_seen.append(mr)
            else:
                missing_sessions += 1

        # Also determine model from usage or rc if not seen in transcripts
        if not models_seen:
            for r in reversed(usage_by_job.get(jid, [])):
                if r.get("model"):
                    models_seen.append(r["model"])
                    break
        if not models_seen and rc and rc.get("model"):
            models_seen.append(rc["model"])

        model_raw = models_seen[-1] if models_seen else None
        model_norm = normalize_model(model_raw, agent)

        usable = len(sess_metrics) > 0 and missing_sessions == 0
        drop_reason = None
        if not sess_windows:
            usable = False
            drop_reason = "no_session_linked"
        elif len(sess_metrics) == 0:
            usable = False
            drop_reason = "transcript_and_usage_missing"
        elif missing_sessions > 0:
            # Partial attempts missing: flag and drop from clean fit so we don't undercount
            usable = False
            drop_reason = f"partial_attempts_missing_{missing_sessions}_of_{len(sess_windows)}"

        tokens_in = sum(m["tokens_in"] for m in sess_metrics) if sess_metrics else None
        tokens_in_uncached = sum(m["tokens_in_uncached"] for m in sess_metrics) if sess_metrics else None
        cached_read = sum(m["cached_read_tokens"] for m in sess_metrics) if sess_metrics else None
        cache_create = sum(m["cache_creation_tokens"] for m in sess_metrics) if sess_metrics else None
        tokens_out = sum(m["tokens_out"] for m in sess_metrics) if sess_metrics else None
        tokens_total = sum(m["tokens_total"] for m in sess_metrics) if sess_metrics else None
        turns_usable = bool(sess_metrics) and all(m.get("turns_usable") for m in sess_metrics)
        turns = sum(m["turns"] for m in sess_metrics) if turns_usable else None

        rec = {
            "job": jid,
            "merged": j.get("merged"),
            "agent": agent,
            "model_raw": model_raw,
            "model": model_norm,
            "sessions_total": len(sess_windows),
            "sessions_measured": len(sess_metrics),
            "attempts_recorded": j.get("attempts"),
            "returns_recorded": j.get("returns"),
            "tokens_in": tokens_in,
            "tokens_in_uncached": tokens_in_uncached,
            "cached_read_tokens": cached_read,
            "cache_creation_tokens": cache_create,
            "tokens_out": tokens_out,
            "tokens_total": tokens_total,
            "turns": turns,
            "turns_usable": turns_usable,
            "sources": sorted(sources_used),
            "usable": usable,
            "drop_reason": drop_reason,
        }
        results.append(rec)

        audit_by_agent[agent]["total"] += 1
        if usable:
            audit_by_agent[agent]["usable"] += 1
            if turns_usable:
                audit_by_agent[agent]["usable_with_turns"] += 1
        else:
            audit_by_agent[agent][f"dropped:{drop_reason}"] += 1

    out_path = PROBE_DIR / "tokens_per_job.json"
    out_path.write_text(json.dumps({"jobs": results, "audit": {k: dict(v) for k, v in audit_by_agent.items()}}, indent=2))

    print(f"Wrote {len(results)} jobs to {out_path.relative_to(REPO_ROOT)}")
    print("\n=== Token usability audit by agent ===")
    tot_all = tot_usable = 0
    for ag, c in sorted(audit_by_agent.items()):
        tot_all += c["total"]
        tot_usable += c["usable"]
        print(f"  {ag:8s}: total={c['total']:3d}, usable={c['usable']:3d} (with_turns={c['usable_with_turns']:3d}) | { {k: v for k, v in c.items() if k.startswith('dropped:')} }")
    print(f"  {'TOTAL':8s}: total={tot_all:3d}, usable={tot_usable:3d}")

    by_model = Counter(r["model"] for r in results if r["usable"])
    print("\n=== Usable jobs by normalized model ===")
    for m, n in by_model.most_common():
        print(f"  {m:18s}: {n}")

    return {"jobs": results, "audit": audit_by_agent}


if __name__ == "__main__":
    extract_all()
