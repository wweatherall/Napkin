# Big answers: does the window stutter? (T212, H261)

**Answer: yes, three times, and only one of them is about the size of the answer.** On 200 boards the worst answer
frame is **247 ms, on opening**, and 176 ms of that is drawing, not decoding or building. The one you'd feel most is
the **first Push/Pull of a launch: its draft takes 200 ms**, then 12 ms every time after. Warming two materials at
startup removes it (tried). A **reload after FreeCAD saves is 89 ms**. JSON decode is 6 ms and can stay where it is.

## How it was measured

Godot 4.6, Compatibility renderer, FreeCAD 1.1.4, Apple M1, 16 GB. A 200-board, 601-op model (the H254 fixture unit
forty times, plus one push). A copy of `viewport/` with timing points drove itself with simulated keys and mouse.
Three runs of each; they agree within a few ms. **The machine was busy: 1-minute load average 9 to 21** (Spotlight and
other system daemons, GarageBand, another worker), so treat the numbers as no better than this Mac's. Frames weren't
capped to the display (median 2 ms), so on screen each would round up to a refresh.

"Frame" is one main loop turn, during which no input is handled. "First draft" is from your action to the first
frame drawn that shows it.

## What each case costs (ms, median of three)

| Case | First draft | Longest frame | Frame that takes in the answer | Felt? |
|---|---|---|---|---|
| Open | 4,500 (worker start, FreeCAD, answer) | 365: the window's first draw, before any model | **247** | yes, input stuck; once per launch |
| First Push/Pull | **200** | **189**: drawing the draft | 20 | **yes**, on your first action |
| Later Push/Pull | 12 | 21 | 21 | no |
| Undo from the cache, first | 45 | 45: the key press itself | 14 | no (just under 50) |
| Undo from the cache, again | 21 | 20 | 15 | no |
| Undo past the cache | 10,900 (FreeCAD rebuilds) | 61 | 61 | barely; the 11 s wait is the problem |
| Reload after FreeCAD saved | 5,000 from the save | **89** | **89** | yes, if you're orbiting |

The answer frames, split (about 361 KB, 391 KB on reload):

| Answer | JSON decode | Handler: mesh files | Handler: building nodes | Handler: putting on screen | Handler: rest | Drawing | Whole frame |
|---|---|---|---|---|---|---|---|
| Open (200 boards built) | 6 | 9 | 35 | 3 | 9 | 176 | 247 |
| Push/Pull (2 built) | 6 | 0 | 1 | 2 | 8 | 2 | 21 |
| Undo past the cache (200 built) | 6 | 9 | 25 | 3 | 10 | 4 | 61 |
| Reload (200 built, 2 changed) | 7 | 11 | 24 | 4 | 35 | 3 | 89 |

The columns don't quite add to the whole frame (a few ms is the rest of the loop). "Handler: rest" on reload (35 ms)
wasn't split further.

- **The open draw is a first-time cost.** Reload and rebuild also put 200 new nodes on screen and draw in 3 ms, so
  176 ms is some one-time GPU setup. Which one, I haven't found: warming a plain board material and the wave shaders
  didn't change it.
- **The first draft is the same kind of cost**, and found: with a board material and the two `confirm_wave*` shaders
  drawn once in `_warm_up_previews`, the first draft came in 13 ms (three runs: 14, 13, 12) against 200. The price is
  a longer first frame at launch (365 → 646 ms), before the model has arrived; time to the open model didn't grow
  (4.4 s). I warmed the three together, so I don't know which of them matters.
- **A reload rebuilds every board though two changed.** Mesh files are named from `Shape.hashCode()`
  (`worker/export.py:shape_key`), and after a reopen none of 1,723 shapes keeps its hash. So all 200 files get new
  names, and the window reads and builds all 200. The same happens on a rebuild.
- **The cached undo's 45 ms is on the input side**, not the answer: 28 ms is in the first `sync_started` of an undo
  (1 ms the second time). One early trial run saw 92 ms; the nine timed runs saw 43 to 48.

The existing `--perftest` (40 boards with 24 holes each, one run, load 9) gave 48, 49 and 53 ms answer frames.
`--heavytest` wasn't run: its script clicks places on one particular holed panel.

## What to do, cheapest first

1. **Warm the wave shaders and a board material at startup.** A few lines in `main.gd`; removes the only stall on an
   ordinary action (G01). Worth doing.
2. **Name mesh files by their content**, not by `hashCode`, so unchanged boards stay on screen after a reload or a
   rebuild. Should take about 35 ms off the 89 (estimate, not tried). The worker would pay for hashing the bytes.
3. **Leave the open frame** unless it bothers you. To go further, first find what the 176 ms of drawing is; adding
   boards over several frames might spread it (untried).

Not worth it now: decoding off the main thread (saves 6 ms) and smaller replies (a Push/Pull's 361 KB answer is a
21 ms frame).

## Rerunning it

The scripts are in `comitatus/04_Personal_Space/sonnet-coder/Code_Experiments/h261-frame-probe/`. Codex built the
model script and most of the timing points; the driver, the drawing and undo timings and the runs are mine.
