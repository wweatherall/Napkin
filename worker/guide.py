"""I90: Napkin construction guides live in the op journal, outside FreeCAD's model."""

from common import OpError

FARTHEST_MM = 1000000       # 1 km: well inside what the window's camera sees (4 km), and a line there is still drawn whole

CONTRACTS = [
    {
        "type": "guide",
        "fields": {
            "point": {"kind": "Point"},
            "direction": {"kind": "UnitDirection", "required": False, "viewport_only": True},
        },
        "refers_to": [],
        "creates": ["id"],
        "tool": "viewport/tools/guide_tool.gd",
    },
    {
        "type": "delete_guides",
        "fields": {},
        "refers_to": [],
        "creates": ["id"],
        "tool": "viewport/menus.gd",
    },
]
JOURNAL_ONLY_OPS = frozenset(contract["type"] for contract in CONTRACTS)


class GuideActions:
    def op_guide(self, op):
        if max(abs(v) for v in op["point"]) > FARTHEST_MM:
            raise OpError(f"a guide has to be within {FARTHEST_MM} mm of the origin, or it can't be drawn")
        return []

    def op_delete_guides(self, _op):
        return []
