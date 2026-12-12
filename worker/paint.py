"""Paint and grain (T15, M03): materials on a board definition, grain directions.

Auto-discovered `PaintActions`: `op_set_material` sets the shared definition's `SSMaterial` and Tip `ShapeMaterial`
(`set_tip` carries it forward); `SSGrain` is definition-local (defaults to longest axis) and `op_turn_grain` switches
longest/middle axes."""
import FreeCAD as App
import Part
from board_kinds import linear_row_of, row_answers
from common import OpError, material_card, unit
from export import PALETTE

CONTRACTS = [
    {
        "type": "set_material",
        "fields": {
            "targets": {"required": True, "kind": "[string]"},
            "material": {"required": True, "kind": "string"},
        },
        "refers_to": ["targets"],
        "creates": ["id"],
        "tool": "viewport/appearance.gd",
    },
    {
        "type": "turn_grain",
        "fields": {
            "targets": {"required": True, "kind": "[string]"},
        },
        "refers_to": ["targets"],
        "creates": ["id"],
        "tool": "viewport/appearance.gd",
    },
]


class PaintActions:
    """Part of Model (model.py): works through self on the FreeCAD document."""

    def op_set_material(self, op):
        """Paint (T15): the material goes on the board's definition (so linked copies share it) and, as a FreeCAD
        material card, on its current solid (ShapeMaterial), where FreeCAD's FEM and renderers read it."""
        key = op["material"]
        card = material_card(key) if key else None
        if key and card is None and key not in PALETTE:
            raise OpError(f"unknown material '{key}'")
        changed = []
        for t in op["targets"]:
            dfn = self.definition(self.body(t))
            if not hasattr(dfn, "SSMaterial"):
                raise OpError(f"'{t}' has no material field", about=[t])
            dfn.SSMaterial = key
            if card is not None and hasattr(dfn, "ShapeMaterial"):
                dfn.ShapeMaterial = card
            tip = getattr(dfn, "Tip", None)
            if card is not None and tip is not None and hasattr(tip, "ShapeMaterial"):
                tip.ShapeMaterial = card
            changed += [b for b, o in self.bodies().items() if self.definition(o) is dfn]
        return changed

    def grain_local(self, dfn):
        """The board's grain in its own frame: as set, else along its longest edge (M03)."""
        g = getattr(dfn, "SSGrain", None)
        if g is not None and g.Length > 1e-9:
            return g
        return self.board_axes(dfn)[0]

    @staticmethod
    def board_axes(dfn):
        tip = getattr(dfn, "Tip", None)
        row = linear_row_of(dfn)
        if row_answers(row).step == "turn":
            tip = row.BaseFeature             # one board: the whole row's box changes with its number of copies
        bb = tip.Shape.BoundBox if tip is not None else Part.getShape(dfn).BoundBox
        # Rounded, so edges that tie but for round-off keep X, Y, Z order, live and reopened alike.
        axes = sorted([(bb.XLength, App.Vector(1, 0, 0)), (bb.YLength, App.Vector(0, 1, 0)), (bb.ZLength, App.Vector(0, 0, 1))],
                      key=lambda a: -round(a[0], 6))
        return [a[1] for a in axes]

    def op_turn_grain(self, op):
        """Turn the grain 90 degrees in the board's face (Q30): between its longest and its middle edge."""
        changed = []
        for t in op["targets"]:
            dfn = self.definition(self.body(t))
            if not hasattr(dfn, "SSGrain"):
                raise OpError(f"'{t}' was made before grain direction existed: make it unique or redraw it", about=[t])
            long_ax, mid_ax, _ = self.board_axes(dfn)
            g = self.grain_local(dfn)
            dfn.SSGrain = mid_ax if abs(g.dot(long_ax)) > 0.9 else long_ax
            changed += [b for b, o in self.bodies().items() if self.definition(o) is dfn]
        return changed

    def across_local(self, dfn):
        """Across the board's width: the one of its two long edges the grain doesn't run along."""
        long_ax, mid_ax, _ = self.board_axes(dfn)
        return mid_ax if abs(self.grain_local(dfn).dot(long_ax)) > 0.9 else long_ax

    def grain_key(self, obj):
        """What grain_world reads that export's shape_key doesn't: the SSGrain set on the board's definition, through a
        mirror to its source (a mirror's own shape and Normal are in its shape_key; its source's shape and turn change
        the mirror's shape). Export keys its entry cache on shape_key and this (H464): a Turn Grain changes no shape,
        so without it the window would keep the old grain."""
        ref = self.board(obj)
        if ref.is_mirror:
            return ("mirror", self.grain_key(ref.mirror_source))
        g = getattr(ref.definition, "SSGrain", None)
        return (ref.definition.Name, (g.x, g.y, g.z) if g is not None else None)

    def grain_world(self, obj, which="grain"):
        """The grain (or across-the-width) direction as the board appears, through instances and mirrors."""
        ref = self.board(obj)
        if ref.is_mirror:
            g = self.grain_world(ref.mirror_source, which)
            n = unit(obj.Normal)
            return g - n * (2 * g.dot(n))
        dfn = ref.definition
        return obj.Placement.Rotation.multVec(self.grain_local(dfn) if which == "grain" else self.across_local(dfn))
