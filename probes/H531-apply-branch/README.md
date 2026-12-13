William’s branch replay example, with the geometry and refusal recorded in [the H531 result](../../docs/handoff/H531-apply-a-branch.md).

From the worktree root, run the following to build the board from scratch and capture the menu, rail and expanded history.

```sh
python3 tools/job.py run -- tools/TEST_YOUR_CODE_FAST.sh --section model_history_rail:apply_branch --shots="$PWD/scratch/H531-shots"
```

The fixture undoes two moves and a round, cuts 4 mm from the board, then applies the two moves. It tries the round from Board history and reopens the saved model to check the two copies and their sources.
