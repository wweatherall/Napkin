#!/usr/bin/env python3
"""Tests for tools/reading_cost.py token counting and per-kind breakdown (H555).
Summary line: READING COST TESTS: N passed, M failed."""

from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reading_cost

RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))


def measure_events(events):
    repo = SimpleNamespace(root=HERE.parent, old_roots=())
    return reading_cost.measure([events], repo, "HEAD", str(HERE.parent))


# 1. Codex rollout interleaving token_usage_record and event_msg/token_count
#    must count only event_msg/token_count once (no false epoch resets), and
#    duplicate cumulative token_count rows must be ignored.
codex_interleaved = [
    {"timestamp": "2026-12-12T10:00:00Z", "type": "session_meta", "payload": {"id": "codex-1", "model": "gpt-6.2-sol"}},
    {"timestamp": "2026-12-12T10:00:01Z", "type": "token_usage_record",
     "payload": {"thread_token_usage": {"input_tokens": 2000, "cached_input_tokens": 1000, "cache_write_input_tokens": 0, "output_tokens": 100, "total_tokens": 2100}}},
    {"timestamp": "2026-12-12T10:00:02Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 1000, "cached_input_tokens": 600, "cache_write_input_tokens": 50, "output_tokens": 80, "total_tokens": 1080}}}},
    {"timestamp": "2026-12-12T10:00:03Z", "type": "token_usage_record",
     "payload": {"thread_token_usage": {"input_tokens": 4000, "cached_input_tokens": 2000, "cache_write_input_tokens": 0, "output_tokens": 200, "total_tokens": 4200}}},
    {"timestamp": "2026-12-12T10:00:04Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 2500, "cached_input_tokens": 1800, "cache_write_input_tokens": 50, "output_tokens": 150, "total_tokens": 2650}}}},
    # Duplicate cumulative emission: must not double-count.
    {"timestamp": "2026-12-12T10:00:05Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 2500, "cached_input_tokens": 1800, "cache_write_input_tokens": 50, "output_tokens": 150, "total_tokens": 2650}}}},
]
m_codex = measure_events(reading_cost.read_codex(codex_interleaved, "codex-1").events)
expected_codex_kinds = {"fresh_input": 650, "cache_write": 50, "cache_read": 1800, "output": 150}
check("codex interleaved counts once", m_codex["tokens_total"] == 2650, m_codex["tokens_total"])
check("codex interleaved kinds match", m_codex["tokens_by_kind"] == expected_codex_kinds, m_codex["tokens_by_kind"])
check("codex interleaved kinds sum to total",
      sum(m_codex["tokens_by_kind"].values()) == m_codex["tokens_total"],
      (m_codex["tokens_by_kind"], m_codex["tokens_total"]))

# 2. Codex real epoch restart (resumed or compacted rollout restarting its count).
codex_epoch = [
    {"timestamp": "2026-12-12T10:00:00Z", "type": "session_meta", "payload": {"id": "codex-2", "model": "gpt-6.2-sol"}},
    {"timestamp": "2026-12-12T10:00:01Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 1000, "cached_input_tokens": 400, "cache_write_input_tokens": 0, "output_tokens": 50, "total_tokens": 1050}}}},
    {"timestamp": "2026-12-12T10:00:02Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 3000, "cached_input_tokens": 2000, "cache_write_input_tokens": 0, "output_tokens": 150, "total_tokens": 3150}}}},
    # Real epoch restart: cumulative count drops below previous 3150.
    {"timestamp": "2026-12-12T10:05:00Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 500, "cached_input_tokens": 200, "cache_write_input_tokens": 0, "output_tokens": 25, "total_tokens": 525}}}},
    {"timestamp": "2026-12-12T10:05:05Z", "type": "event_msg",
     "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 1200, "cached_input_tokens": 700, "cache_write_input_tokens": 0, "output_tokens": 75, "total_tokens": 1275}}}},
]
m_epoch = measure_events(reading_cost.read_codex(codex_epoch, "codex-2").events)
expected_epoch_kinds = {"fresh_input": 1000 + 500, "cache_write": 0, "cache_read": 2000 + 700, "output": 150 + 75}
check("codex real epoch restart counts both epochs", m_epoch["tokens_total"] == 3150 + 1275, m_epoch["tokens_total"])
check("codex epoch kinds match", m_epoch["tokens_by_kind"] == expected_epoch_kinds, m_epoch["tokens_by_kind"])
check("codex epoch kinds sum to total",
      sum(m_epoch["tokens_by_kind"].values()) == m_epoch["tokens_total"],
      (m_epoch["tokens_by_kind"], m_epoch["tokens_total"]))

# 3. Claude streaming duplicate requestId + all four token kinds.
claude_rows = [
    {"type": "assistant", "timestamp": "2026-12-12T10:00:01Z", "sessionId": "claude-1", "requestId": "req-1",
     "message": {"id": "msg-1", "model": "claude-sonnet-5-5",
                 "usage": {"input_tokens": 10, "cache_creation_input_tokens": 500, "cache_read_input_tokens": 1000, "output_tokens": 20}}},
    {"type": "assistant", "timestamp": "2026-12-12T10:00:02Z", "sessionId": "claude-1", "requestId": "req-1",
     "message": {"id": "msg-1", "model": "claude-sonnet-5-5",
                 "usage": {"input_tokens": 10, "cache_creation_input_tokens": 500, "cache_read_input_tokens": 1000, "output_tokens": 80}}},
]
m_claude = measure_events(reading_cost.read_claude(claude_rows, "claude-1").events)
expected_claude_kinds = {"fresh_input": 10, "cache_write": 500, "cache_read": 1000, "output": 80}
check("claude total keeps max per request", m_claude["tokens_total"] == 1590, m_claude["tokens_total"])
check("claude kinds match", m_claude["tokens_by_kind"] == expected_claude_kinds, m_claude["tokens_by_kind"])
check("claude kinds sum to total",
      sum(m_claude["tokens_by_kind"].values()) == m_claude["tokens_total"],
      (m_claude["tokens_by_kind"], m_claude["tokens_total"]))

# 4. Gemini PLANNER_RESPONSE token kinds.
gemini_rows = [
    {"type": "PLANNER_RESPONSE", "created_at": "2026-12-12T10:00:01Z", "model": "gemini-4-hydrogen-medium",
     "input_tokens": 300, "cache_read_tokens": 2000, "output_tokens": 120},
]
m_gemini = measure_events(reading_cost.read_gemini(gemini_rows, "gemini-1").events)
expected_gemini_kinds = {"fresh_input": 300, "cache_write": 0, "cache_read": 2000, "output": 120}
check("gemini total matches", m_gemini["tokens_total"] == 2420, m_gemini["tokens_total"])
check("gemini kinds match", m_gemini["tokens_by_kind"] == expected_gemini_kinds, m_gemini["tokens_by_kind"])
check("gemini kinds sum to total",
      sum(m_gemini["tokens_by_kind"].values()) == m_gemini["tokens_total"],
      (m_gemini["tokens_by_kind"], m_gemini["tokens_total"]))

passed = sum(RESULTS)
failed = len(RESULTS) - passed
print(f"READING COST TESTS: {passed} passed, {failed} failed")
sys.exit(0 if failed == 0 else 1)
