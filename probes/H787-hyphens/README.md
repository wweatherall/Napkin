# H787: 1-3/4" read as 1/4

`repro.gd` types into a fresh model's measurements box with default preferences and prints what the tool gets.

    Godot --headless --path viewport --script res://../probes/H787-hyphens/repro.gd

On main (0d14c13f): `1-3/4"` -> 6.35 mm (0.25 in), `24-1/2` -> 596.9 mm (23.5 in).
On the H787 branch: 44.45 mm (1.75 in) and 622.3 mm (24.5 in); the first one sets the model's hyphens to join.
