# H827: One list of links — Properties screenshots on William's five-panel door

Real window screenshots of Properties showing **Follows** and **Followed by** (W17) with the unified `linked` colour on
William's five-panel door (`probes/H699-ties/door_ops.py` with board names):

- `rail_2_properties.png`: Rail 2 selected — **Follows** (`Left stile · right face`, `Right stile · left face`) and **Followed by** (`Panel 2`, `Panel 3`, open because ≤ 3 lines), each with `Untie`, and teal chains on the door.
- `stile_l_properties_folded.png`: Left stile selected — **Follows** (mortise trims) and **Followed by** starting folded (`▸ Followed by (N)`) because it has more than 3 followers (rows not built yet).
- `stile_l_properties_expanded.png`: Left stile with **Followed by** expanded (`▾ Followed by (N)`), rows built lazily on click.

To re-run:
```sh
python3 -c '
import json, sys
sys.path.insert(0, "probes/H699-ties")
import door_ops
ops = door_ops.door_ops(with_joinery=True)
names = {"stile_l": "Left stile", "stile_r": "Right stile", "rail_bottom": "Bottom rail",
         "rail_1": "Rail 1", "rail_2": "Rail 2", "rail_3": "Rail 3", "rail_4": "Rail 4", "rail_top": "Top rail",
         "panel_1": "Panel 1", "panel_2": "Panel 2", "panel_3": "Panel 3", "panel_4": "Panel 4", "panel_5": "Panel 5"}
for i, (bid, label) in enumerate(names.items()):
    ops.append({"id": f"rn_{i}", "type": "rename", "kind": "board", "object_id": bid, "label": label})
open("scratch/h827_door_ops.json", "w").write(json.dumps(ops))
'
cp probes/H827-one-list-of-links/door_shots.gd viewport/tests/quick/
H827_DOOR_OPS="$PWD/scratch/h827_door_ops.json" H827_SHOTS_DIR="$PWD/probes/H827-one-list-of-links" ./tools/quicktest.sh --section door_shots
rm -f viewport/tests/quick/door_shots.gd scratch/h827_door_ops.json
```
