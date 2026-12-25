Measures how today's followers (fits, ties, stops, tapes, trims) find a face again, loop and lag, for the design in docs/proposals/follower.md. Findings are there; H818's Response has the short list.

- `went.py`: the proposed finder, "where did this face go?". Not app code.
- `finders.py`: 17 edits to a board, each asked of today's four finders and `went.py`. Wrong: fit 3, board tie 3, stop 3, face tie 2, proposed 0.
- (Both tables are now worker tests: `worker/test_followers.py`, H825.)
- `awkward.py`: 28 whole actions on today's code. `LATE` means something still moved at the next, unrelated action. `CASES="23 24"` runs only those.
- `order.py`: can the repairs run in one pass? H699's door: by board 13 of 13 boards are in or behind a loop, by step 0. William's 2026-12-22 221346: 4 of 22, and 0.
- `shots.gd`: the door screenshots; `pictures/*.html`: the mock-ups drawn over them.

Rerun, from the checkout (each under two minutes):

    python3 tools/freecad_probe.py probes/H818-follower/finders.py
    python3 tools/freecad_probe.py probes/H818-follower/awkward.py
    python3 tools/freecad_probe.py probes/H818-follower/order.py
    NAPKIN_BUNDLE="$HOME/Documents/Napkin/Feedback/2026-12-22 221346" python3 tools/freecad_probe.py probes/H818-follower/order.py
