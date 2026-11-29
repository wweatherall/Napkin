# T183 — Where offsets live, and a simpler way

For William, 2026-11-29. Mark up as you like: `~~remove~~`, `==add==`, `{comment}`.

## Today, in your `Array example.FCStd` (X only)

| Object in the tree | X | What it really does |
|---|---|---|
| Rectangle (the base) | 1180 | where you first drew it |
| Board (the hidden definition) | -1360 | nothing for the copies: links use their own placement |
| Board 1 (a link) | -1360 | the move you made |
| Each copy | -1360 + n × 1060 | a formula from the Array object |

The first board's corner is at **-180** (1180 - 1360), and no object says -180. FreeCAD allows this; it is the tangle
you described.

## Proposal: one number says where a thing is

| Object | Holds |
|---|---|
| The base drawing | its shape, at zero inside its board (corner for a rectangle, centre for a circle or polygon) |
| A drawing on a face | its place on that face only |
| A board, or a copy of it | **where it is in the model** (-180 above) |
| The hidden definition | zero |
| An array | the offset between copies, nothing about where the first one is |

So: a board's Placement is where it is; everything under it is measured from it.

## What it costs

- The worker builds the base at zero and puts the position on the board. Moves already change the board, so they stay.
- Fits, cuts, mirrors, assemblies and arrays all use positions and must be checked one by one.
- Files made before the change keep their old offsets until the one-time updater (A43), at the end.

## Your call

1. Adopt "the board's Placement is where it is"? (Recommended, after a small trial.)
2. Zero point for a rectangle: its corner, or its centre? (Corner recommended: it matches how you draw and measure.)
3. Do this before or after the array change? (After the trial H229 reports, before arrays are built, so arrays are only
   built once.)
