Delete and Make Unique on polar rows (H503).

- `spacings.py`: what moves a PartDesign::PolarPattern's copies in FreeCAD 1.1.4. `Mode = Extent` spreads `Angle` evenly
  and ignores `Spacings`; `Mode = Spacing` steps by `Offset`, and a `Spacings` entry other than -1 replaces that one gap
  (negative angles too).
- `row_positions.py`: every kind of row, loose and in an assembly: do the boards stay where they were after Delete and
  Make Unique, after undo, and after reopening? `ROWS=linear,ortho` picks kinds. A case that is wrong prints why.
  At H503 every polar case is right; what is still wrong is older and in the other kinds (a linear /N row with a copy
  gone spreads out again, Make Unique on a whole row at once is refused, deleting a board of a component's first
  station takes the rest of that station with it).
- `after_edits.py`: outside cuts, mirrors, Number and a whole-row move after the first board or a middle copy went.
