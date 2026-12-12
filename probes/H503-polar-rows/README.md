Delete and Make Unique on polar rows (H503).

- `spacings.py`: what moves a PartDesign::PolarPattern's copies in FreeCAD 1.1.4. `Mode = Extent` spreads `Angle` evenly
  and ignores `Spacings`; `Mode = Spacing` steps by `Offset`, and a `Spacings` entry other than -1 replaces that one gap
  (negative angles too).
- `row_positions.py`: every kind of row, loose and in an assembly: do the boards stay where they were after Delete and
  Make Unique, after undo, and after reopening? `ROWS=linear,ortho` picks kinds. A case that is wrong prints why.
- `after_edits.py`: outside cuts, mirrors, Number and a whole-row move after the first board or a middle copy went.
  The H516 cases also check the edited copy's volume after deleting the first board, the status of fitting a row copy,
  and the native occurrence and solid counts after detaching a PolarPattern copy. Each case checks undo and reopening.
