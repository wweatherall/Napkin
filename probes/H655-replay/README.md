# Replaying William's bundles through the real window (H655): findings in the H655 brief's Result

`replay.gd` is a quick section. It loads one bundle's ops and another bundle's camera, then plays a third bundle's
pointer moves, clicks, scrolls and typed keys between two times, through the window's real input path. For each
event it prints the snap the tool showed: its kind, where the marker was on screen, how far that was from the
pointer in pixels, the grid step and the tip. For each scroll it prints the camera distance next to the recorded
one, which checks the replay is on track. At the end it prints the camera next to the bundle's final camera, and
any ops the replay made.

How to run it: copy it to `viewport/tests/quick/h655_replay.gd` (delete it afterwards), then

    F=~/Documents/Napkin/Feedback
    H655_OPS="$F/2026-12-19 202241" H655_CAM="$F/2026-12-19 202241" H655_EVENTS="$F/2026-12-19 202342" \
    H655_FROM=-59829 H655_TO=-25004 H655_TOOL=guide tools/quicktest.sh --section h655_replay

and read the `H655` lines in the `vp1.log` under the `logs:` folder it names. `H655_PAN=1` treats middle-button
drags as pans (Shift held); `H655_SHOTS=1` with `--shots=<dir>` takes a picture after each click.

- Start from a camera you know: a bundle's final camera holds until the next orbit, pan or zoom. Scrolls replay
  exactly (the 202342 replay matched every recorded distance to 4 decimals, and the final camera and both guides
  William made, to the last digit). Before H655, orbits and pans don't replay, because bundles kept neither the
  modifiers nor the camera. Since H655 every pointer entry carries `mods`, and `cam` (target, yaw, pitch, dist)
  wherever the camera changed, so any entry can be a starting camera.
- Give it the ops from before the window: the ops of the bundle sent just before, so it makes the window's own
  ops again.
- The bundles' times are milliseconds before Send. A bundle overlaps the one before it by up to 60 s.
