# H465 undo past the cache

Times the worker's rebuild on H261's 200-board fixture. Findings and both timing rounds are in
[Undoing past the cache](../../docs/proposals/undo-past-cache.md).

From this worktree, run with FreeCAD 1.1.4:

```sh
python3 tools/job.py run -- python3 probes/H465-undo-past-cache/run.py
```

The default revisions are H261 (`c6bea585`) and H465's claiming commit (`f217921f`, same worker as H452).
Use `--old`, `--current`, or `--rounds` to repeat the comparison. Each revision is extracted under
`scratch/H465-*/`. Each case starts a fresh FreeCAD process with its own model and config files.
The runner prints both timing rounds and writes their breakdowns and recompute call counts to
`round-1.json` and `round-2.json` in that scratch folder. The JSON includes process CPU timings.
Handler timings sum nested calls, and recompute calls are timed separately.

The script builds the 601-op H261 fixture, opens it, pushes the left side, undoes that push, then times undo
of the pre-open shelf push through `serve.run_sync`. The first two undos reach journal lengths 601 and 600.
Autosaves after the post-open push and its undo mirror the quiet periods in H261's one-push run.
The two checkpoint trials place real saved copies of the 570- or 600-op prefix in the cache before the final
undo. All trials check the rebuild path, replay count, op status, and board count. The checkpoint trials also
compare board bounds, dimensions, volumes, visibility and material against the current worker's empty rebuild.
