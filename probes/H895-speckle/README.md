Every kind of lit surface the window draws, photographed as the app draws it and again with only its diffuse shading swapped, and how much of it speckles (H895). Findings below and in H895's Response.

    probes/H895-speckle/speckle.sh <checkout> <folder> [software]     # about 15 s; `software` draws on the CPU (Mesa), about 40 s

Share of neighbouring pixels that differ by more than 6 of 255, on an Intel HD 3000 (Mesa 26.3.3, OpenGL 3.3, Godot 4.6.1):

| Surface | Burley (before) | Lambert (now) | Mean colour without the fault: Burley, Lambert |
|---|---|---|---|
| outside the piece you're in (board, circle) | 35.8% | 0.0% | 218 223 230, 218 222 229 |
| hidden, shown | 40.4% | 7.9% (its own edge lines cross the square) | 198 206 217, 197 205 216 |
| draft | 47.9% | 0.0% | 240 218 142, 239 217 142 |
| cut | 47.9% | 0.0% | 180 139 235, 179 139 234 |
| faded, faint | 36.1% | 0.0% | 223 229 234, 223 229 234 |

- The last column is the software renderer, which has no such fault, so it stands in for the Mac: a step of 1 in 255 at most.
- A shader that names no diffuse is Lambert already in Godot 4.6: the two wave shaders draw the same as asked for Lambert (3.8% and
  1.3%, their pattern), and 45% and 38% if asked for Burley. Only a StandardMaterial3D defaults to Burley.
- `pictures/`: before, now, and before without the chip's fault (software). `the-circle-beside-the-piece.png` is H895's own gesture
  by mouse (probes/builds/drive), before and now, enlarged below.
