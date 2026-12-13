# T359: The real cause of each correction H542 counted

William, 2026-12-13: "What I care about is the cause of the line changes (feature additions shouldn't be included)."

H542 ([job-quality-probe.md](job-quality-probe.md)) found, by `git blame`, every line a job added that a later commit changed within 14 days, then sorted each change by the later commit's kind and title words. H550 read the change itself: the later diff, the brief or bug report it answered, and the source job's brief and response. Probe: [`probes/H550-correction-causes/`](../../probes/H550-correction-causes/README.md). Every reading is in `pairs.csv` there, one line of evidence each.

**Short answer:** of the 110 pairs H542 put in (a) coder error, (b) brief gap or (c) William, **19 are a fault in the source job's code or brief** (13 coder, 6 brief). 27 are William changing his mind or asking for more after trying it, 20 are older faults the source job only touched, 8 are a fault elsewhere, 35 are new behaviour or a planned refactor, 1 is unclear. H542's (a) overcounted coder errors about 5 to 1 (13 of 65).

## What was read

- All 110 pairs H542 sorted into (a) 65, (b) 15, (c) 30, and a random 40 of its 707 (d) pairs (seed 550). A pair is H542's unit: one source job, one later commit, the lines between them.
- Each pair got a **cause** and a **severity** (what William would have seen):
  - `coder`: the source job's code was wrong against its brief, or missed a case any test of that feature would try.
  - `brief`: the code did what the brief said; the brief was wrong or silent on a case nobody had foreseen.
  - `william`: he changed his mind or specified more after trying it (his words in the later brief).
  - `inherited`: the fault was older (or in a helper everyone used); the source job only moved or touched the line.
  - `nearby`: the fix rewrote the line, the fault was elsewhere.
  - `feature`: new behaviour or a planned refactor, not a fault. Left out of every rate below.
  - `unclear`: one pair (H207 / H334, the `--add-dir` order).
- **Counted** causes, as the brief asks: `coder`, `brief`, `william`. I also report coder alone, since `william` is not the coder's fault.
- The boundary between `coder` and `brief` is a judgement. My rule: if a test of the feature as briefed would have caught it, `coder`; if it took real use to find a case the brief did not mention, `brief`. For example H281's save check compared bounding boxes as briefed and FreeCAD's cached triangulation shrank them (`brief`); H310's fillet matched a curve by `TypeId` and missed the three-roundings corner (`coder`).

## What each of H542's categories really was

| H542 said | pairs | coder | brief | william | inherited | nearby | feature | unclear |
|---|---|---|---|---|---|---|---|---|
| (a) coder error | 65 | 13 | 5 | 6 | 16 | 6 | 18 | 1 |
| (b) brief gap | 15 | 0 | 1 | 1 | 4 | 2 | 7 | 0 |
| (c) William | 30 | 0 | 0 | 20 | 0 | 0 | 10 | 0 |
| (d), random 40 of 707 | 40 | 0 | 0 | 1 | 1 | 0 | 38 | 0 |

- **(a)** was a fifth coder error (13 of 65). Its big pieces were not faults: H340 ("one board-kind layer", 85 + 93 + 26 + 24 lines) is a planned refactor that touched H308, H311, H330, H336 and H337's lines; H519 and H505 rewrote lines in new behaviour.
- **(b)** read "brief omitted the sloped/tilted case" off the later brief's wording. Four of the 15 are one root cause, `Geo.arr3` rounding unit normals to 0.001 in every tool (H473), counted against four source jobs. It was an old helper, so `inherited`.
- **(c)** held up as William's decisions (20 of 30); the other 10 were features (his new rulings, a refactor of the line).
- **(d)**: 38 of 40 are features, as H542 said. Two are faults: H331 (`BoundBox` loose on fillet faces, `inherited`) and H308 / A53 (William's ruling changed, `william`). So unread (d) pairs hide about 5% faults (2 of 40; 95% interval roughly 1 to 17%), 35 pairs of 707, most of them `inherited` or `william`. Treat unread (d) as `feature` for H549, and know it is a small undercount.

## Severity of the 19 coder and brief faults

| What William would have seen | pairs | which |
|---|---|---|
| wrong model or data | 5 | 41 board lost on reopen (a fit mode read as float), 49 fillet corner export, 53 row copies' volume x3, 70 polar copies jump after Delete, 81 snap to a neighbour's edge |
| a crash or crash report | 2 | 16 `take` AttributeError, 57 macOS crash report from a probe's Qt shutdown |
| a false alarm | 1 | 32 save check reported a box that did not move |
| nothing in the model (tools, tests, logs, idle windows) | 11 | 6, 14, 15, 28, 31, 34, 74, 75, 85, 96, 99 |

Only 5 of the 19 would have changed what he saw in a model; 11 touched tools or tests.

## Per model and per size

H542's numbers next to the origin-traced re-read ones (H552 traced all 28 `inherited` and `nearby` pairs in `(a+b+c)` back to their originating commit; shared faults are counted once, and pre-H200 / `external` origins are listed below without being counted). "Counted" is coder + brief + william. H542's (a) column is its pair count per 1,000 app lines added by the job (rerun today, so a little different from its write-up).

| Source / origin model | code jobs | lines added | H542 (a) jobs | H542 (a) / 1k L | H542 (b) jobs | origins: coder | brief | william | counted / job | counted / 1k L | coder / 1k L |
|---|---|---|---|---|---|---|---|---|---|---|---|
| opus | 25 | 6669 | 12 (48%) | 2.40 | 0 | 4 | 1 | 3 | 0.32 | 1.20 | 0.60 |
| sonnet | 103 | 11949 | 11 (11%) | 1.00 | 2 | 2 | 2 | 4 | 0.08 | 0.67 | 0.17 |
| sol | 59 | 14424 | 7 (12%) | 0.69 | 6 | 3 | 1 | 6 | 0.17 | 0.69 | 0.21 |
| hydrogen | 68 | 11306 | 13 (19%) | 1.50 | 2 | 5 | 3 | 12 | 0.29 | 1.77 | 0.44 |
| neon | 16 | 8059 | 6 (38%) | 1.12 | 2 | 4 | 0 | 1 | 0.31 | 0.62 | 0.50 |
| astra | 2 | 204 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Origin `For:` size | code jobs | lines added | H542 (a) jobs | H542 (a) / 1k L | coder | brief | william | counted / job | counted / 1k L | coder / 1k L |
|---|---|---|---|---|---|---|---|---|---|---|
| small | 71 | 4651 | 5 (7%) | 1.08 | 1 | 0 | 4 | 0.07 | 1.08 | 0.22 |
| medium | 83 | 12950 | 16 (19%) | 1.47 | 7 | 3 | 6 | 0.19 | 1.24 | 0.54 |
| large | 51 | 20809 | 19 (37%) | 1.30 | 9 | 1 | 5 | 0.29 | 0.72 | 0.43 |
| pre-P89 (no size) | 71 | 15236 | 11 (15%) | 1.05 | 2 | 3 | 12 | 0.24 | 1.12 | 0.13 |

(One source job, H299, has no model in the ledger; its fault, pair 41, is in no model row. One `codex-auto-review` job has one `william` pair.) Of the 28 `inherited` and `nearby` pairs in `(a+b+c)`: 11 trace to post-H200 jobs (3 duplicate faults already counted in H550, and 6 add distinct new faults: Opus +2 coder in H496/H503, Neon +2 coder in H317, Hydrogen +1 coder in H378 and +1 brief in H371, Sol +1 coder in H430); 15 (9 distinct faults, including the 5 `Geo.arr3` pairs) trace to commits before H200; 2 trace to `external` Godot limits (trimesh back-face ray hits in H344, Float32 arc endpoints). Read the counts, not the rates: every model has 2 to 5 coder faults, so one fault moves a rate by 0.1 to 0.3 per 1,000 lines.

## Which of H542's findings survive

- **Model ranking: mostly not.** H542 had Opus worst (2.40 `(a)` per 1,000 lines, 3.5 times Sol). After tracing inherited and nearby faults to their origins and counting each distinct fault once, coder faults per 1,000 lines are Opus 0.60 (4 faults), Neon 0.50 (4 faults), Hydrogen 0.44 (5 faults), Sol 0.21 (3 faults), Sonnet 0.17 (2 faults). Opus and Neon are higher than in H550 (H496/H503 added 2 coder faults to Opus; H317 added 2 coder faults to Neon), while Hydrogen's high counted rate (1.77) is still mostly `william` (12 faults: small jobs he tuned by hand). With only 2 to 5 coder faults per model, no pair of models differs by more than small-number noise. By size, medium has the highest coder rate (0.54 per 1,000 lines, 7 faults), ahead of large (0.43, 9 faults) and small (0.22, 1 fault).
- **Opus's 0% brief gaps and the "same-model blind spot": no.** The 0% came from the later brief not saying "omitted X". Real brief gaps are rare (7 distinct faults across the 150 pairs): Opus 1 (H281 / H325), Sonnet 2, Hydrogen 3, Sol 1, Neon 0. Opus is not at 0, and the numbers cannot tell Opus from Sol. The blind-spot idea is not supported; it is not refuted either (H542's own open question 3, a non-Opus integrator briefing Opus, is still the real test).
- **Neon's rate: holds on counted faults, narrows on coder faults.** Neon had the biggest diffs (8,059 lines in 16 jobs) and the lowest counted rate (0.62 per 1,000 lines, 5 faults across 2 jobs), though H317's row bugs raise its coder rate from 0.25 to 0.50 per 1,000 lines (4 faults: 3 in H317, 1 in H375). It is still well below Opus (1.20) and Hydrogen (1.77) on counted faults, and still small numbers.
- **Corrections are rarer than H542 said.** Even after attributing inherited and nearby faults to their post-H200 origins, there are 19 distinct coder faults and 7 brief gaps across the 150 pairs (plus 9 distinct pre-H200 faults and 2 external Godot limits).

## Same family

52 of the 150 pairs have a source coded by Opus or Sonnet (same family as me, Sonnet 5.5); 14 of those are counted causes. My reading could lean toward blaming or sparing them. Check: the share of `coder` + `brief` readings is 7 of 52 (13%) for Opus and Sonnet sources and 12 of 98 (12%) for the others, so I don't see a lean, but William should spot-check. The sample is in [`results.md`](../../probes/H550-correction-causes/results.md) ("For William to spot-check"): 15 same-family pairs (10 counted, 5 not) and 15 others at random, each with its `git show` and my one line of evidence. The full reading is in `pairs.csv` (`same_family` column).

## For H549

`probes/H550-correction-causes/pairs.csv`: one row per pair read; use `cause` (or `counted`) instead of H542's category for a bug-versus-feature comparison, and `origin_job` / `origin_model` / `origin_cause` for where `inherited` and `nearby` faults originated. It covers 150 of H542's 817 pairs; the other 667 (d) pairs were not read and are about 95% `feature`.

## Limits

- One reader, and the same family as part of the data. Boundaries (`coder` against `brief`, `inherited` against `nearby`) are judgements; each is one line in `pairs.csv`.
- Pairs are H542's, aggregated per source job and later commit; a later commit that fixes four jobs' lines (H473, H516, H519) appears four times. The cause table counts pairs, not distinct faults.
- Blame only finds lines a later commit changed within 14 days. A fault nobody fixed, or fixed after 14 days, is not here.
- `pairs.csv` ids refer to `pairs_selected.json`; H542's classifier needs rerunning to regenerate the other files.
