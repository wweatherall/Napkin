William's five-panel door, replayed live in a test window: how many tie chains stay on screen, where the blue tint stands, and what the drawing's bar shows. Findings below and in H793's Response.

Before (main, 2026-12-23): each Move left its guessed ties behind, 39 drafts by the last one with 6 real ties
(`before-ties.png`, the same picture as William's 220745). After: none left (`after-ties.png`, `after-tint.png`);
a selected board shows its own (`after-one-board.png`). The bar: `bar-parts.png`, `bar-sheets.png`.

Where the door's drawing went, on a busy Mac: views of 13 different parts 4.0 s, the assembly 1.0 s, the plans page
1.4 s, the save 2.0 s, the PDF's 16 sheets 4.0 s (1.1 s of it Qt looking up a font).

Rerun (each takes about a minute; `H793_BUNDLES` is William's Feedback folder):

    cp probes/H793-highlight-and-ties/replay_door.gd viewport/tests/quick/h793_probe.gd    # chains and tint, step by step
    cp probes/H793-highlight-and-ties/drawing_bar.gd viewport/tests/quick/h793_bar.gd      # the bar
    H793_BUNDLES="$HOME/Documents/Napkin/Feedback" tools/quicktest.sh --section h793_probe --shots=<dir>

The lines start `H793` in the run's `vp1.log`; delete the copies afterwards. `replay_door.gd` gives each action
`history_apply`, which makes the window predict it from the op alone, so no tool has to be driven.
`time_drawing.py`: `ROOT=$PWD MODEL=<door.FCStd> OUT=<dir> freecadcmd time_drawing.py`; the model comes from
`python3 tools/replay_bundle.py "2026-12-22 221424" --model <door.FCStd>`.
