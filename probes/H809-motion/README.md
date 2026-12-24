The light on highlights (T578, H809): strips of a hover, the next board, a selection, a pull and a cut at 0, 40, 80, 140 and 200 ms; findings below and in H809's Response.

- `motion.gif` at real speed, `motion-slow.gif` five times slower: hover, select, pull, cut.
- `hover-and-selected.jpg`: both end states in one still. On the ivory: bare 248,247,244; hovered and selected are Astra's
  `#8CBCEB` at 16% and 38% on screen (the shader's `#6D99D7`, taken back through the filmic curve).
- `pull-let-go.jpg`: a pull just before and just after the click. `#E6AE51` is not taken back through the curve: corrected, it
  was orange beside the draft it turns into; left alone, the two are one amber.
- Frame time, the pointer swept 640 steps over the view, vsync off, 1440 x 900, M1, two runs each, mean ms (95%):

  | | before | after |
  |---|---|---|
  | raised-panel door, Select | 4.82, 4.77 (6.3) | 4.77, 4.83 (6.3 to 6.4) |
  | raised-panel door, Push/Pull | 5.00, 5.08 (6.6) | 4.85, 4.97 (6.4 to 6.5) |
  | William's curved boards, Select | 4.66, 4.73 (6.2 to 6.3) | 4.74, 4.96 (6.2 to 6.6) |
  | William's curved boards, Push/Pull | 6.83, 6.80 (7.9) | 6.94, 6.81 (7.9 to 8.3) |

  No difference beyond what two runs of the same code show. The slowest frame of any run was 10.7 ms, before and after.

Rerun, each under a minute, outside the sandbox (it opens a window):

    probes/H809-motion/motion.sh <checkout> <folder> [light|dark]                 # pictures, every 20 ms
    probes/H809-motion/strips.sh <folder> <out>                                   # strips and GIFs
    probes/H809-motion/motion.sh <checkout> <folder> light --sweep-only           # frame times; nothing else running
