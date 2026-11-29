# T182 — Blue means too many things

For William, 2026-11-29. Mark up as you like: `~~remove~~`, `==add==`, `{comment}`.

## Blue today (read from the code)

| # | Where | Meaning there |
|---|---|---|
| 1 | Selected boards and drawings | selected |
| 2 | Face or board under the cursor | about to be picked |
| 3 | Other copies while you edit one | linked |
| 4 | Outline of an array's original | the original |
| 5 | Fill of a drawn rectangle, circle or polygon | a 2D shape |
| 6 | Drawn lines (navy) | a 2D shape |
| 7 | "On face" snap marker | snapping |
| 8 | The Z axis and its lock | an axis |
| 9 | Selection box dragged left to right | box select |
| 10 | Buttons and the Parametric badge | the interface |

## Proposal

![[T182-colours.svg]]

- **Blue = selected** (1, 2, 9, and the interface accent, as on a Mac).
- **Teal = linked** (3, 4): one new colour with one meaning.
- **Graphite = 2D drawing** (5, 6). A drawing turns blue only when selected, like everything else.
- The axis guides and snap markers (7, 8) stay: they follow SketchUp and only show while you draw.

This adds two lines to G07 ("one meaning per colour"): blue is selected, teal is linked.

## Your call

1. Teal for linked copies? (Recommended.) The other choice is a pale blue, which keeps the overload.
2. Graphite drawings? (Recommended.) Risk: a faint grey fill is harder to see on a grey face; it needs trying by eye.
