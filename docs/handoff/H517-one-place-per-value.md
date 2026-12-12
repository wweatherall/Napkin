### H517 — One place per value: the Tunables table and follow-ups keep themselves

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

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

Response — Codex, 2026-12-12 (codex-juniper-1212-135405):

Branch `codex/h517-one-place-per-value`, code `57bc86ed`. No new decision IDs. The proposed commit supplies
the table's values and locations, including source-only commits. The hook rejects a divergent edit to the generated
section and points to the source. Hopper saves include the regenerated section in the same commit. The save command
also reconciles Git's ordinary index while preserving unrelated staged and unstaged changes.

**Table diff against `8eb0eeaf`.** 60 → 78 rows. Of the 54 names retained, 30 kept the same value text and 24
now show the equivalent source spelling, including the wave duration and grid fade expressions. For example,
`1800 s` became `30 * 60`, and grid fade became `Vector2(dist * 1.5 + 0.5, dist * 3.5 + 1.5)`.
The grouped quota row became the actual 5-hour and weekly settings:

| Agent | Old documented floor | Actual 5-hour | Actual weekly |
| --- | ---: | ---: | ---: |
| Claude | 0.25 | 0.30 | 0.30 |
| Codex | 0.10 | 0.31 | 0.03 |
| Gemini | 0.10 | 0.15 | 0.01 |

The hopper edit adds marker comments. Its 19 values are the same as before. The existing metrics and integrator
settings use their qualified TOML names. The table also picks up five previously unlisted settings
(`SAVE_CHECK_MAX_S`, `SERVE_IDLE_EXIT`, `TIE_CRUMBLE_MS`, `TIE_LOCK_MS`, and `units.default`).
The undo count comes from FreeCAD at runtime, with journal replay beyond it (A28). The simulator is a command
listed in the tools guide. The table omits the runtime undo count and the simulator command.

The file cell changed for 36 retained rows. The destinations are `viewport/waves.gd` (13),
`viewport/preferences.gd` (12), `viewport/camera_rig.gd` (2), `viewport/grid.gd` (2),
`viewport/save_prompts.gd` (2), and one each in `viewport/board_view.gd`, `viewport/main.gd`,
`viewport/presenter.gd`, `viewport/worker_process.gd`, and `worker/serve.py`.

The audit found two unused opaque-wave uniforms (`draft_alpha` and `softness`), draft-alpha shader defaults
that were always replaced by the board material, and a documented `TEST_LANES=0` override that had fallen back
to the lane count. The shader defaults now come from the wave setup, and zero bypasses the lane limit.
The 19 hopper values and 15 user preferences all have readers. The duplicate preference defaults and
worker environment fallbacks now come from one definition each. New mismatch records carry the actual viewport
tolerance, so diagnostics no longer repeat its value. The hopper reader retains its separate recovery values for
missing or invalid TOML. The guides cite named tunables and the advisory check reports likely numeric copies
on the lines where they occur.

A brief can close an anchored entry from References, and `QUEUE_A_JOB.py --follow-up` closes it when it queues
the Work list item. The merge keeps concurrent additions, and the generated table uses both branches' definitions.
Disposable commits exercised both closure paths, hand-edit refusal, source-only regeneration, and hopper save
isolation. The integration suite passed 157 checks.

Changed from the brief: the definitions needed markers and shared defaults; updated
`tools/hopper_settings.toml`, `tools/job.py`, `tools/lanes.py`, `tools/launch.py`, `viewport/board_view.gd`,
`viewport/camera_rig.gd`, `viewport/grid.gd`, `viewport/inference.gd`, `viewport/main.gd`,
`viewport/mismatch_log.gd`, `viewport/preferences.gd`, `viewport/presenter.gd`, `viewport/save_prompts.gd`,
`viewport/ties.gd`, `viewport/tools/tool.gd`, `viewport/ui.gd`, `viewport/waves.gd`,
`viewport/worker_process.gd`, `worker/plane_fit.py`, `worker/save_check.py`, and `worker/serve.py`; these
files supply the actual values or consume the shared definitions.

Changed from the brief: the generated table and closures needed commit wiring; updated `.githooks/pre-commit`
and added `tools/tunables.py`, `tools/follow_ups.py`, and `tools/staged_text.py`; both workflows use staged
content and preserve separate working edits.

Changed from the brief: the Board template, to-do reader, and guides needed the new names; updated
`BOARD.md`, `tools/org_todos.py`, `docs/protocol.md`, and `viewport/tools/CLAUDE.md`; the commit hook
rebuilt `docs/dependency-map.md` from the imports and preloads.

Changed from the brief: wave values were repeated or unused in the shaders; updated
`viewport/confirm_wave.gdshader`, `viewport/confirm_wave_lines.gdshader`, and
`viewport/confirm_wave_opaque.gdshader`; the live and warm-up material paths now share the same source.

Behaviour choices: `TEST_LANES=0` disables the shared limit while retaining test supervision; P99, P106.

Behaviour choices: the classic numeric defaults and the existing Preferences grid-follow behavior still apply;
P106, I03b.

Result: 57bc86ed; clean full quick gate passed 1,286 viewport checks and every feature suite, including 2,741 scenario, 157 integration and 38 handoff checks; generated 78 Tunables rows with current locations and hopper floors, closed referenced follow-ups at commit, and removed the copies of named values from the guides.
