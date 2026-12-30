Replay William’s eight pointer traces and inspect the fit of Board 2. Findings are in the H933 handoff.

From the root of a Napkin job worktree with the original bundles in
`~/Documents/Napkin/Feedback/2026-12-29 HHMMSS/`, run the window check as a temporary section.

```sh
cp probes/H933-snaps/replay.gd viewport/tests/quick/h933.gd
python3 "$COMITATUS"/09_Tools/engine/job.py run --limit 1800 -- tools/quicktest.sh --section h933
mv viewport/tests/quick/h933.gd* scratch/
```

The probe loads each journal, backing out the action under test where needed. It restores the recorded
camera at selected mouse samples in a 1280 × 800 window and prints the marker, pick, tool and sent op.
For 201551 it uses the axis equivalents of the Dvorak left-hand keys before the sampled motion.
Set NOTES to a space-separated subset of the times in PICKS to shorten the run.

For the worker alone, replay the proposed fit and print the pad frame and shape before and after update.

```sh
python3 "$COMITATUS"/09_Tools/engine/job.py run --limit 1800 -- python3 tools/freecad_probe.py probes/H933-snaps/fit.py
```

Append `-- --small` for just the two boards and the initial pulls.
