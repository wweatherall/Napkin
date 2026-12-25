How each board looks, and whether it can be clicked, for every reason in theme-board.md's table and the pairs that
can happen together, before and after H821 put the decision in one function (`selection_view.show_board`).

Scene A, ten boards in a line, nothing entered: wood, hidden with Hidden geometry on (pale), deleted, a wave, a
fade, pale + wave in both orders, fade then wave, wave then fade; then the context applied again, Hidden geometry
off, two waves ending (on a pale board, on a faded one), and a real Push/Pull answered by FreeCAD under its wave.
Scene B, a row of three linked copies with the middle one entered: teal siblings, grey outsiders, a wave on a teal,
a grey and the entered board, fades, the context again, the waves ending.

Each step prints a `LOOK` line per board (shown, look, edges shown / wave on the edges, collision layers: 1 picked,
8 faded, 0 not picked) and takes a picture. `before.txt` and `after.txt` are those lines.

What changed (all intended):
- A wave ending no longer paints wood over a pale (hidden) board, a teal sibling or a grey outsider (A4 b5, B3 b1,
  B3 b5). Before, they stayed wood until the next context refresh.
- A wave started on a pale, teal or grey board no longer covers that look (A1 b2, B1 b1, B1 b5); the wave still runs
  on a teal board's edges, as it did after a context refresh.
- A fade lasts through a context refresh (A2 to A4): before, `apply_context` cleared every fade and asked the live
  gesture to fade again; this probe fades directly, with no live gesture, so its "before" lines lose the fade there.
  In the app the gesture's reveal put the same boards back, so nothing changes on screen.
- A board that's gone keeps whatever material show_board gives it, unseen (A3 b2, b5).

Rerun, outside the sandbox (it opens a window), about a minute:

    probes/H821-board-looks/board_looks.sh <checkout> <folder>
    Godot --headless --script $PWD/probes/H808-looks/pair.gd -- <before> <after> <out>   # joins the pictures
