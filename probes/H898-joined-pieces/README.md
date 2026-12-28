# H898: the pieces of a joined board in Properties

- `probe.py`: what Properties lists after wings and a hub are joined (and nested, copied, in a row, cut, intersected,
  inside a component), and what typing a piece's radius or width then does.
- `unique.py`: a copy of a joined board shares its pieces; after Make unique it has its own.
- `panel.png`: the panel after the hub's radius was typed as 14 mm (the quick section `properties:_joined_pieces`).

Run either with `tools/RUN_ONE_TEST.sh probes/H898-joined-pieces/<file>`, and read the `==` lines in its log.
