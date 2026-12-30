Replays the four refused edge cuts and the length edit from William's printed part. The H931 handoff records the results.

From the job worktree, with the original 2026-12-29 feedback folders under
`~/Documents/Napkin/Feedback/`, run

```sh
python3 "$COMITATUS"/09_Tools/engine/job.py run --limit 1800 -- python3 tools/freecad_probe.py --timeout 1500 probes/H931-edge-refusals/replay.py -- --check 210435 202122 202509 202844 210636
```

Pass just the times you want. The probe prints the last keys and rebuilds each
model from its ops, then feeds the exact failed request from worker.log to an in-memory
document. The 210435 request was still in flight when the note was sent, so it comes from
ops.json instead. With `--check` it also retries the suggested subsets at the original size.
On 210435 the search stops early, so the marked edges alone cannot establish a working subset.

To compare the same whole-board request against the main revision merged for the return, run

```sh
mkdir -p scratch/h931-main
git archive 793a1c52 worker | tar -x -C scratch/h931-main
python3 "$COMITATUS"/09_Tools/engine/job.py run --limit 1500 -- python3 tools/freecad_probe.py --timeout 1200 probes/H931-edge-refusals/replay.py -- --baseline 210435
```

For 210435, `Timing fits` covers the initial makeFillet attempt with its edge lookup and validity check.
`Timing refusal` measures the subsequent search separately. Both exclude rebuilding the model from the journal.
