Drives one Napkin test window by simulated mouse and keyboard, a step at a time (H780; H781 and H782 use it).

    D=probes/builds/drive/drive.py          # from the code base's checkout; run outside the sandbox
    python3 $D start 1600x1000              # opens the window (no focus, top left), prints the first picture's path
    python3 $D do "key r" "click 731 697" "move 800 600" 'type 30,60\n'
    python3 $D do "menu"                    # lists the menu bar, with greyed and ticked items
    python3 $D stop

Each `do` runs its steps in order, waits for FreeCAD and the wave, then prints a picture's path, the tool, the status
line, the hint, the tooltip, the typed box and any engine errors. Look at the picture before the next step. Its pixels
are the coordinates.

| Step | What it does |
|---|---|
| `move X Y` / `click X Y` / `dclick X Y` | glide there / click / double-click |
| `drag X1 Y1 X2 Y2` | press, move, release |
| `... right`, `... middle`, `... shift`, `alt`, `cmd`, `ctrl` | after a mouse step: that button, those keys held |
| `scroll X Y N` | N wheel notches at X Y; positive zooms in |
| `pan X Y DX DY` / `pinch X Y F` | trackpad gestures |
| `key r`, `key cmd+a`, `key escape`, `key left` | press and release (`keydown` / `keyup` to hold) |
| `type 45\n` | type text; `\n` is Enter |
| `lefthand dvorak faint` | left-hand keys on, with that layout (`qwerty`, `dvorak`, `azerty`) and overlay (`full`, `faint`, `hidden`); `lefthand off` |
| `place q`, `place shift+z` | the key at that QWERTY place, as the layout sends it (`placedown` / `placeup` to hold) |
| `repeat 10` | the repeats the Mac sends while a key stays down: after `keydown x` or `placedown q`, before its release |
| `menu Napkin > Preferences` | opens Preferences (`key cmd+,` does too) inside the window: click it like the rest. Its file is the session's own |
| `look` | the camera, the lock, whether an action is under way, the last action |
| `menu File > Export > 3D print` | pick the first menu item whose path starts so |
| `wait 2`, `shot` | wait seconds; just a picture |

- Orbit is a right-drag: left/right turns, **down tilts toward top view**, up tilts toward eye level.
- The session folder is `scratch/drive/` (`DRIVE_DIR=` changes it): pictures, `model.FCStd`, exports, `steps.log`
  (every step sent), `engine.out`, `worker.log`.
- A closed or hung window: `stop`, then `start`; it reopens `model.FCStd`. For a new model, delete that file or use
  another `DRIVE_DIR`. It opens zoomed far out.
- A step that never settles is given 20 s, then the reply notes `STILL BUSY` or `A WAVE NEVER FINISHED`: that's a find, so log it (H849).
- The window quits after 30 minutes without a command.
- The menu bar is the Mac's, outside the window, so `menu` reads it and calls the item's own callback. A greyed
  item can't be picked. 3D print writes the 3MF and does not open a slicer on the screen.
- Native file dialogs (File > New, Open) can't be driven.
- `start` copies `drive.gd` into `viewport/tests/suites/` while the window loads, then removes it; no app file changes.
