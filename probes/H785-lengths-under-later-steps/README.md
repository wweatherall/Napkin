What a size typed in Properties does to the steps after it, and what looking after them costs every action. Findings: brief H785's Result and the ruling it adds.

Run from the checkout: `probes/H785-lengths-under-later-steps/run.sh <script.py> <case ...>`. Each case is its own freecadcmd, all
at once, printed in order. Nothing is written to a model. `NAPKIN_ROOT=<another checkout>` runs its worker (`repro.py` only:
`cost.py` measures `later_steps.py`, which is new here).

- `repro.py`: William's hook and tabletop as H780 and H781 recorded them. Cases: `top` (40, 30 and 24 in long under a 1/4
  fillet), `hook` (arm 45 and 25, with and without its fillets), `dims` (Properties' Dimensions at every step), `words` (each
  refusal in an inch model), `ops` (the recorded actions).
- `cost.py x`: process CPU that `hold` and an untouched `settle` add to one action, on 200 boards of 3 steps.
  2026-12-23: 9.0 ms and 5.5 ms.
