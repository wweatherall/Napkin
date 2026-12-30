# T683 · Pull along red or green on an upright diagonal face

William's December 29 note 201551, clarified December 30 (I174).

## Looking down on the part

Each dot on the left moves 10 mm along red to its partner. The two slanting edges stay parallel. The new end has the same shape and height as the original.

```
              B ●───────────────● B′
               /               /
              /               /       ↑ green
           A ●───────────────● A′     └──→ red
                  10 mm
```

On a 45° face this gives 7.071 mm of perpendicular separation. The box reads 10 mm. A cut sweeps the same outline inwards from the actual face, leaving any material outside that sweep alone.

## Left hand while pulling

Physical positions, shown here with QWERTY labels. Keep the user's layout legends and existing colours. Dim keys carry no axis action.

| State | W ↑ blue | A ← green | D → red |
|---|---|---|---|
| Start the pull | Dim | Lit | Lit |
| Press D | Dim | Lit | Selected |
| Press A | Dim | Selected | Lit |
| Press A again | Dim | Lit | Lit |

Ordinary arrows do the same. Blue lies in this face. Trying blue keeps the current direction and says “Blue runs along this face. Try red or green.” Rotate the example to exchange colours. On a compound angle show every usable axis. On an axis-aligned face the only through direction already matches ordinary Push/Pull. Do not offer a redundant constraint. Keep free Push/Pull perpendicular.

## Try it

Drag, switch axes, type 10, commit, undo, redo, reopen. Every corner should follow the selected axis. Compare the preview with FreeCAD for a joined pull, a separate piece and a pocket. The companion probe uses native Pad and Pocket with a custom direction in body coordinates and AlongSketchNormal off. It writes disposable examples into a fresh temporary folder.
