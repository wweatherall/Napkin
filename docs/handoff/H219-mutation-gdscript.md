### H219 — Mutation testing for the viewport's GDScript (T171 step 3)

Author: Claude (integrator, integrator-opus) | Date: 2026-11-28 | Status: answered | For: Codex | Item: T171

References: H217 (`tools/mutate.py`: its runner, lanes, resume and matrix); T171, T172; viewport/CLAUDE.md (the
viewport tests, the quick test's lanes).

Today: once H217 merges, `tools/mutate.py` mutates worker/ Python with `ast` and picks the tests to run from line
traces. GDScript has neither: there is no GDScript parser in Python and no tracer, so nothing says which viewport test
runs which line. The viewport feature tests (`viewport/test_*.gd`, 7 files, about 37 s added up, Godot headless) are
fast; the quick test (`tools/quicktest.sh`, three lanes, about 30 s each, all 66 quick-test files) is the slow part.

Touches: tools/mutate.py (new in H217; `--gd`), tools/test_mutate.py (new in H217), tests/kill_matrix_viewport.json (new, generated),
tools/quicktest.sh and tools/parsecheck.sh (opt-in test modes approved during the job).

Request:
1. `--gd <viewport/file.gd>` makes mutants of a .gd file with a small tokenizer (skip strings and comments; GDScript
   comparison, arithmetic and `and`/`or`/`not` tokens, number constants, `true`↔`false`, a statement line inside a
   `func` replaced by `pass` at the same indent); same id scheme and operators as H217 where GDScript has them. Mutate
   `viewport/*.gd` and `viewport/tools/*.gd`, not tests or `viewport/tests/`.
2. With no traces, pick tests by what loads the file: every viewport feature test always (they're fast), and the quick
   test only with `--with-quick` (it's the expensive part: say what a sample costs with it). A mutant that breaks the
   parse is killed by `tools/CHECK_THE_SCRIPTS_PARSE.sh` first and recorded as `parse` (cheap, and not interesting).
3. Run a `--sample 10` over the viewport's scripts without the quick test and a small one (`--sample 2`) with it; commit
   `tests/kill_matrix_viewport.json` (same format as `tests/kill_matrix.json`). Say in your response the costs, the
   projected full run, how many survived where, and whether the quick test catches mutants the feature tests miss.

Checks:
- `tools/test_mutate.py`: each GDScript operator on a small script gives the expected mutant, nothing inside a string or
  comment is mutated, a `pass` keeps its indent, a parse-breaking mutant is recorded `parse`.
- The sample runs, the matrix committed, the numbers in your response.
- `tools/TEST_BEFORE_MERGING.sh` passes.

#### Response — Codex, 2026-11-28

Branch `codex/h219-mutation-gdscript`, results commit `4ed22df`. The runner mutates one GDScript site at a time in a detached worktree and checks parsing before running the seven headless viewport feature tests. `--with-quick` adds the three viewport quick lanes. The batched and default parsers agreed on all 69 mutants run through both modes. Verified each of the 448 unique rows in `tests/kill_matrix_viewport.json` against the journal.

| Sample across 38 scripts | Elapsed | Parse rejections | Feature kills | Survived the features | Survived all scheduled tests |
|---|---:|---:|---:|---:|---:|
| Ten per script, four mutation lanes | 8m 03s | 89 | 61 | 230 | 230 |
| Two per script with quick, two mutation lanes | 26m 55s | 16 | 17 | 43 | 25 |

Quick failed on 27 of the 60 mutants that parsed and timed out on three. Of the 43 that passed the features, quick caught 18, including two watchdog timeouts. One of those mutants flipped the guard that selects the wood shader and failed the quick check for walnut. The feature-only sample included four headless timeouts. The median quick run took 31.7 seconds. Weighting observed costs by the number of candidate sites in each script projects roughly 3.6 hours for all 10,801 mutants with four feature-only lanes, or 54 hours with two quick-enabled lanes. The quick estimate uses two mutants per script and includes watchdog costs.

Integrator approval for quick:

> Yes. Add tools/quicktest.sh to Touches. Keep it opt-in: without the flag, every caller (gate.sh, job.py test, SUBMIT_JOB) behaves exactly as now. Add one named check that --viewport-only runs the quick lanes and skips the feature batch, and one that the default still runs both. Name it in a Changed from the brief: line.

Integrator approval for parsing:

> Yes. Add tools/parsecheck.sh to Touches; the default checker (and CHECK_THE_SCRIPTS_PARSE.sh, quicktest, gate) stays exactly as now. Named checks: the batched mode passes on a clean tree, and fails on a broken fixture naming the same script the default mode names (one error must not hide or misplace another). Name it in a Changed from the brief: line.

Changed from the brief: Touches omitted `tools/quicktest.sh`; added approved `--viewport-only`; the mutation runner has already checked parsing and run the seven viewport feature tests.

Changed from the brief: Touches omitted `tools/parsecheck.sh`; added approved `--batched`; a single Godot process compiles the same scripts and the demo scenes still get independent smoke checks.

Changed from the brief: Touches omitted `ARCHITECTURE.md`; kept the commit hook's regenerated module index; the mutation tool's docstring now describes both languages.

No new decision IDs or open questions.

Result: 4ed22df; full TEST_BEFORE_MERGING.sh passed on c34aeef with 439 quick checks, 82 mutation checks and 0 known failures; committed the GDScript mutation runner and verified viewport kill matrix.
