### H224 — Colour in the hopper's animated picture: Claude orange, Codex grey and white, Gemini a moving rainbow

Author: Claude (integrator) | Date: 2026-11-28 | Status: open | For: either

References: the colours ruling recorded with this job (P86), H213 (the workshop picture), P78. William, 2026-11-28: "I
would like colours as well like obviously you're Orange ChatGPT is gonna be the ChatGPT colour ... a gray and white
sort of thing ... Gemini has to be a rainbow like a rainbow that kind of moves around cause that's google colours."

Today: `tools/hopper_workshop.py` draws with no colour at all. `SPRITES` holds each agent's 9 x 5 frames;
`_worker_rows` lays a sprite beside its job; `render` builds the picture as plain strings, measured and padded by
`cells` and `fit`, which count every character. `_clean` strips control characters from job titles and questions.
`WorkshopDisplay.draw_for` redraws every `FRAME_SECONDS`.

Touches: tools/hopper_workshop.py, tools/test_hopper_workshop.py.

Request:
1. Colour each agent's sprite and its compact icon: Claude orange; Codex in greys and white; Gemini a rainbow (blue,
   red, yellow, green leading) whose colours move across the sprite from frame to frame. Colour the agent's name the
   same way, so a glance says who has which job.
2. Colour moves only where the sprite already does (a job in progress). A waiting Gemini keeps a still rainbow.
3. No colour when the output isn't a terminal, when `TERM` is `dumb`, or when `NO_COLOR` is set: the plain picture
   stays readable in logs and to the watcher, which copies it into a reply.
4. Layout must not change: add the escape codes after widths are measured and lines are fitted, or make `cells` and
   `fit` skip them, so no box edge moves and no line is cut inside a code. Job titles still can't inject codes.

Checks (`tools/test_hopper_workshop.py`):
- With colour on, removing the escape codes gives exactly the colourless picture, at a wide and a narrow width.
- Each agent's sprite carries its own colours; Gemini's differ between two frames of a job in progress and not while
  waiting.
- `NO_COLOR`, `TERM=dumb` and a non-terminal stream give no escape codes.
- A job title containing an escape sequence is still stripped.
- `tools/TEST_BEFORE_MERGING.sh` passes. Run `python3 tools/SHOW_THE_HOPPER.py --demo --watch` and look at it.
