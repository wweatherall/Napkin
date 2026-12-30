# H928 — Toolbar hint on an open groove's floor

Pictures of Push/Pull's toolbar hint when hovering and pulling the floor of an open groove, for H928's Result (T614).

- `groove_hover.png`: hovering the open groove's floor with Separate piece picked shows `Whole face: grows this board (always joins)` under the Push/Pull button (no Option/Alt offered).
- `groove_pulling.png`: pulling the groove's floor 25 mm up past the top keeps the same hint while the amber prism rises; the plain top (left), closed hole (middle) and drawing (right) are visible on the same board.

## Rerun

```bash
tools/quicktest.sh --section bugs_we_met:a_grooves_floor_says_it_joins --shots=probes/H928-groove-floor-hint
```
