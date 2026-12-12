### H517 — One place per value: the Tunables table and follow-ups keep themselves

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: tooling
Brief effort: files_read=4 questions=0 revisions=0 full=false

References: P106 (William, 2026-12-12: "any value I or the hopper watcher set should be able to change the
behaviour of the programs"); C06 ("Documentation should be in one spot per idea; if in several, can it be written automatically?");
William, 2026-12-12: a value is kept (1) only if necessary, (2) generated automatically if it can be, (3) if written by
hand, in one place only. C05 (a Python script, not a habit). The integrator's audit, 2026-12-12 (below).

What the audit found:
- The Tunables table in `03_Past_Decisions/decision-log.md` copies each setting's value and file by hand from the code.
  All 45 named values still agree with the code, but only by care. 24 of 60 rows name a file that no longer holds the
  setting (mostly `viewport/main.gd`, from before the window split). The hopper rows have drifted: the table says
  quota floors claude 0.25 / codex 0.10, while `tools/hopper_settings.toml` says 0.30 / 0.31 (and has separate 5-hour
  and weekly floors). Some tunables are named differently in code (`SERVE_MAX_UNSAVED_S` is `self.MAX_UNSAVED_S`
  from an environment variable).
- `docs/follow-ups.md`: `integrate.py` adds lines automatically, but removing them is by hand, so 18 were already done
  or queued (removed today). A follow-up turned into a job or Work list item stays listed unless someone remembers.
- Guides state tunables' values beside their names ("6 lanes (tunable `TEST_LANES`)", "`SERVE_SAVE_CHECK_IDLE_S`
  (20 s)"): a second copy of the number.

Reading path: `python3 tools/log.py show --top` → `tools/log.py` (`add_tunable`, `TUNABLE`) → `tools/sort_decision_log.py`
(the commit habit that tidies the log) → the Tunables section of `03_Past_Decisions/decision-log.md` →
`tools/integrate.py` (where follow-ups are copied, `tunable_rows`) → `tools/hopper_settings.toml`.

Touches: tools/log.py, tools/sort_decision_log.py, tools/integrate.py, tools/test_integrate.py, tools/startup.py,
tools/QUEUE_A_JOB.py, tools/handoff.py, tools/test_handoff.py, tools/check_guide_overlap.py, 03_Past_Decisions/decision-log.md,
docs/follow-ups.md, docs/testing.md, worker/CLAUDE.md, viewport/CLAUDE.md, tools/README.md

Request:
1. Tunables, generated: the code is the one place. Each tunable's definition carries a marker comment saying what it
   does and its decision (for example `# tunable: Grid snap step, mm (I03)`); `hopper_settings.toml` keys are read
   as they are. A script builds the Tunables table (Setting, Value as the code writes it, What it does, File, Decision)
   from the markers, and the commit habit that tidies the decision log regenerates it, so a value or file can't go stale.
   Move each existing row's "does" and decision into its marker; prose rows with no single name (wave duration, grid
   fade, undo steps) get a marker at the code that computes them, or say in your response why not. `log.py add tunable`
   then says to add a marker instead.
2. Follow-ups close themselves: a follow-up a later brief's References name, or a Work list item made from it
   (QUEUE_A_JOB), leaves `docs/follow-ups.md` in that commit. Pick the simplest way to name one (an anchor per line is
   fine) and say it in BOARD.md's template in one line.
3. Guides cite a tunable by name, not its number: drop the numbers written beside tunable names in the guides, and add
   a check (`check_guide_overlap.py` or beside it, advice only) that lists any guide line giving a tunable's value.
4. P106: a value William or the hopper watcher sets must change what the programs do. Each generated row says where
   to change it (the code, `hopper_settings.toml` / `SAVE_THE_HOPPER_SETTINGS.py`, or the Preferences window) and the
   table is marked generated; a hand edit to it is refused at commit, saying where the value really lives. List any
   setting a person can set today that nothing reads (a dead setting), and wire it or remove it.
5. Anything else you find stored twice by hand while doing this: list it in the response; fix it only if small.

What can fail:
- The generated table must match the current one's values (apart from the drifted hopper floors and stale files,
  which it corrects): show the diff in your response.
- `integrate.py`'s merge of two branches' log changes (`tunable_rows`) keeps working, or is simpler because the table is
  generated: `tools/test_integrate.py`.

Result line: the Tunables table generated (rows, and what it corrected), how follow-ups close, guide numbers removed.
