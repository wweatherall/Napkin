"""Check the native dependency direction for a placement holder and its group."""
import FreeCAD as App

doc = App.newDocument("H274")
group = doc.addObject("App::DocumentObjectGroup", "Assembly")
group.addProperty("App::PropertyPlacement", "Placement")
member = doc.addObject("App::Part", "Member")
group.addObject(member)
try:
    member.setExpression("Placement.Base.x", "Assembly.Placement.Base.x")
except Exception as error:
    print("Group expression:", error)
else:
    print("Group dependency accepted:", [obj.Name for obj in group.OutList])
    member.setExpression("Placement.Base.x", None)

holder = doc.addObject("App::Placement", "Holder")
group.addObject(holder)
holder.Placement.Base = App.Vector(100, 0, 0)
holder.Placement = App.Placement(App.Vector(100, 0, 0), App.Rotation())
holder.addProperty("App::PropertyVector", "Step")
holder.Step = App.Vector(3, 4, 0)
member.addProperty("App::PropertyFloat", "Nudge")
member.Nudge = 5
member.setExpression("Placement.Base.x",
                     "Holder.Placement.Base.x + 1 mm * Holder.Step.x * (2 + Nudge / sqrt(Holder.Step.x ^ 2 + Holder.Step.y ^ 2))")
doc.recompute()
print("Separate holder:", member.Placement.Base)
assert abs(member.Placement.Base.x - 109) < 1e-8
