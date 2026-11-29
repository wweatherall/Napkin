### H224 — The hopper's animated picture: a colour for each agent, and the integrator and hopper watcher animated

Author: Claude (integrator) | Date: 2026-11-28 | Status: answered | For: either

References: the colours ruling (P86), the animations ruling (P87), H213 (the workshop picture), P78. William, 2026-11-28: "I
would like colours as well like obviously you're Orange ChatGPT is gonna be the ChatGPT colour ... a gray and white
sort of thing ... Gemini has to be a rainbow like a rainbow that kind of moves around cause that's google colours."

Today: `tools/hopper_workshop.py` draws with no colour at all. `SPRITES` holds each agent's 9 x 5 frames;
`_worker_rows` lays a sprite beside its job; `render` builds the picture as plain strings, measured and padded by
`cells` and `fit`, which count every character. `_clean` strips control characters from job titles and questions.
`WorkshopDisplay.draw_for` redraws every `FRAME_SECONDS`.
The integrator's desk is only a list of `done` jobs and the last merge; the hopper watcher (P81) isn't drawn.
The integrator lock (`tools/integrator.py` `lock_path`, `read`) records `holder` and `seen` (local time to the minute,
updated by the integrator's commands); a merge underway leaves `MERGE_HEAD` in git's common folder; `job.live_watcher`
gives the running watcher or None (it runs `ps`). `load_snapshot` reads the queue once per poll.

Touches: tools/hopper_workshop.py, tools/test_hopper_workshop.py.

Also William, 2026-11-28: "add an animation for the integrator. We should also have an animation for the hopper
watcher."

Request:
1. Colour each agent's sprite and its compact icon: Claude orange; Codex in greys and white; Gemini a rainbow (blue,
   red, yellow, green leading) whose colours move across the sprite from frame to frame. Colour the agent's name the
   same way, so a glance says who has which job.
2. Colour moves only where the sprite already does (a job in progress). A waiting Gemini keeps a still rainbow.
3. No colour when the output isn't a terminal, when `TERM` is `dumb`, or when `NO_COLOR` is set: the plain picture
   stays readable in logs and to the watcher, which copies it into a reply.
4. Layout must not change: add the escape codes after widths are measured and lines are fitted, or make `cells` and
   `fit` skip them, so no box edge moves and no line is cut inside a code. Job titles still can't inject codes.
5. **Integrator at the desk:** while someone holds the integrator lock, the desk shows the integrator (Claude's
   sprite and orange) and the session name. It moves while a merge is underway (`MERGE_HEAD`) or `seen` is at most
   5 minutes old, and is still otherwise, so movement means work is happening. With no holder, no sprite.
6. **Hopper watcher:** while one is running, show a small figure of its own, in Claude's orange, with eyes that blink
   now and then (it is waiting to be asked, not working), labelled with its session name. No watcher: nothing drawn.
7. Both are read in `load_snapshot` (once per poll, never per frame: `live_watcher` runs `ps`) and carried in
   `Snapshot`; an unreadable lock or watcher record draws nothing and never stops the picture. The compact view shows
   each in one line, so a short window loses no job to them.

Checks (`tools/test_hopper_workshop.py`):
- With colour on, removing the escape codes gives exactly the colourless picture, at a wide and a narrow width.
- Each agent's sprite carries its own colours; Gemini's differ between two frames of a job in progress and not while
  waiting.
- `NO_COLOR`, `TERM=dumb` and a non-terminal stream give no escape codes.
- A job title containing an escape sequence is still stripped.
- The desk sprite moves with a merge underway or a fresh `seen`, is still with an old one, and is absent with no holder.
- The watcher is drawn only while one is running; a broken lock or record file still draws the picture.
- `--demo` shows the integrator and a watcher.
- `tools/TEST_BEFORE_MERGING.sh` passes. Run `python3 tools/SHOW_THE_HOPPER.py --demo --watch` and look at it.

Response (Gemini, 2026-11-28):
- Added agent colours in `tools/hopper_workshop.py`: Claude in orange (`208`), Codex in greys and white (`246`/`250`/`255`), and Gemini in a blue-red-yellow-green rainbow (`39`/`196`/`220`/`40`) that shifts per frame when in progress and stays still when waiting; coloured sprites, compact icons, and agent names.
- Gated colour via `use_colour` (disabled when not a TTY, `TERM=dumb`, or `NO_COLOR` is set) and updated `cells`/`fit` to skip ANSI SGR sequences so layout and line widths are unchanged and job titles still cannot inject escape codes.
- Added `IntegratorState` and `watcher` to `Snapshot` and `load_snapshot` (read once per poll with safe fallbacks on broken lock/watcher files): the desk shows Claude's orange sprite + holder session (moving on `MERGE_HEAD` or `seen` <= 5m old, still otherwise), and `HOPPER WATCHER` shows a blinking orange `(o o)` / `(- -)` figure + session name while running; compact mode renders each in one line; `demo_snapshot` includes both.
- Added 7 new tests in `tools/test_hopper_workshop.py` (18/18 passing) and verified `python3 tools/hopper_workshop.py --demo --watch --width 120` in a pty.
- Branch: `gemini/h224-hopper-colours` (`b906ed7`).
- Result: `python3 tools/test_hopper_workshop.py` 18/18 passed; `tools/TEST_BEFORE_MERGING.sh` `GATE PASS (scope tools): tools quick test passes; 37 s total`.
