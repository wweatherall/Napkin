H817's evidence for the faults the efficiency review found by reading: pictures and the mismatch-log table (findings in the brief's Result).

- `wave-on-answer-main.png` / `-fixed.png`: FreeCAD's answer lands mid-wave (answer held, time frozen). On main the
  board's faces are plain while its edges keep the wave; fixed, the wave carries on over the faces.
  Rerun: `tools/quicktest.sh --section read_faults --shots=<dir>` (shot `h817_wave_on_answer`).
- The mismatch log (`user://mismatches.jsonl`, 39 rows from 2026-12-06 to 12-24): `mismatches.py` prints one line a
  row (time, build, action, board, model, worst difference, which sides); `mismatch_ops.py [rows]` the op from the
  model's journal and the ops that tie its board to others (reads William's models only).
- Replaying the logged moves on main: `python3 probes/H817-read-faults/fixtures.py > scratch/h817/fixtures.json`
  (each logged move with the model's ops before it, from its history tree), then copy `h817_replay.gd` into
  `viewport/tests/quick/` and run `H817_FIXTURES=$PWD/scratch/h817/fixtures.json [H817_ROWS=14,23] tools/quicktest.sh
  --section h817_replay`; it prints `H817 ROW n worst=...` per move in the window log (`logs:` folder, vp1.log). Delete
  the copy after. Each replay starts from FreeCAD's confirmed state, so a disagreement left on screen by an earlier
  draft isn't reproduced. FreeCAD's answers matched the logged ones exactly (2026-12-24, on ecab4b98).
