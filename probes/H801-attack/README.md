# H801: the left-hand keys attacked

- `dvorak-mockup-above-app-below.png`, `dvorak-dark.png`, `dvorak-faint.png`, `qwerty-light.png`: the four states (idle, Shift,
  mid-move with blue locked, after a copy with x5 typed), from `tools/quicktest.sh --section left_hand_keys --shots=<dir>`.
- `off_steps.sh <checkout> <its drive.py> <out dir>`: the same 17 rounds of keys, clicks and menus with the mode off. Run it on
  two checkouts (a detached worktree of the older commit works), then `diff` the two `<out dir>.log` and compare the pictures.
  Use the drive.py from before H801 in both: the newer one needs `left_hand.gd`.
- The attacks themselves are the quick section `left_hand_attack`; `drive.py` can now press places (`lefthand`, `place`, `look`).
