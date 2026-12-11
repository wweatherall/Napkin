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

## H468: before and after

`python3 tools/job.py run -- python3 probes/H465-undo-past-cache/run.py --h468 --old <main at the claim> --current <H468>`
(`--h468`: old empty, current empty, current from the checkpoint the reopened file carries; board bounds, dimensions,
volumes, wood and visibility are asserted equal across the three). Milliseconds, 600-op undo of the pre-open shelf
push, 200 boards, load about 4.5 throughout:

| Round | Worker | Start | Replayed | Sync | Export | Native recompute | Four passes (H415 / H444 / H317 / H318) |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | before (3edde47c) | empty | 600 | 11326 | 2060 | 4329 | 1212 / 521 / 471 / 392 |
| 1 | H468 | empty | 600 | 8711 | 2059 | 4262 | 24 / 10 / 10 / 41 |
| 1 | H468 | saved checkpoint at 600 | 0 | 533 | 452 | 2 | 0 / 0 / 0 / 0 |
| 2 | before | empty | 600 | 11082 | 2018 | 4251 | 1189 / 511 / 455 / 378 |
| 2 | H468 | empty | 600 | 8621 | 2040 | 4223 | 23 / 10 / 10 / 39 |
| 2 | H468 | saved checkpoint at 600 | 0 | 558 | 454 | 2 | 0 / 0 / 0 / 0 |

The 601-op file grows from 1.74 MiB to 3.44 MiB: the checkpoint is a second copy of the model, stored beside the floor.
