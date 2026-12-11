Exercises `job.py take <id> --as <integrator session>` (H460) against a scratch queue state; findings are in H460's Result.

Rerun from the worktree root: `mkdir -p scratch && python3 probes/H460-take-by-hand/exercise.py` (prints each step,
ends `ALL OK`). It patches job.py's state path, main view, branch claims and lock check, so it touches no real queue.
