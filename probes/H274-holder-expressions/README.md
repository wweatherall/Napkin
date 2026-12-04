Checks whether FreeCAD can bind a member to a placement on its own group and tests a separate placement holder.

From the checkout, create a directory under `scratch/` for isolated config files. Run
`/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u <scratch>/user.cfg -s <scratch>/system.cfg probes/H274-holder-expressions/placement.py`.
FreeCAD rejects the direct group reference as cyclic. A separate native placement referenced by members recomputes without a group dependency.
