"""I90: Napkin construction guides live in the op journal, outside FreeCAD's model."""

CONTRACTS = [
    {
        "type": "guide",
        "fields": {
            "point": {"kind": "Point", "viewport_only": True},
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
    def op_guide(self, _op):
        return []

    def op_delete_guides(self, _op):
        return []
