# H286 face-pull shots

What pulling a shape off a board's face looks like, before H286 (`before/`: join by default, B a separate board,
on a plain board and inside an entered assembly) and after (`after/`: the default component, ⌥ join, B); findings in
H286's Result. Rerun: copy `h286probe.gd` (before; run it on a commit before H286) or `h286probe_after.gd` into
`viewport/tests/quick/`, add a lane with its name to `QUICK_LANES` in `viewport/tests/quick_runner.gd`, run that lane:
`Godot --path viewport -- --quicktest --quick-lane=7 --out=<dir>/out --shots=<dir>/shots`, then take both back out.

Finding: `before/plain_join_1_draft.png` and `before/asm_join_1_draft.png`: during a joined pull's draft the board
underneath loses its sides and outline (the wave is laid on the confirmed board) until FreeCAD answers; B's draft
(`before/plain_B_1_draft.png`) keeps them. Still true for ⌥ join after H286; the default no longer does it
(`after/after_plain_component_1_draft.png`).
