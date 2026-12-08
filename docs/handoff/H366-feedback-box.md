### H366 — Feedback box: William's note plus what just happened, in one saved bundle

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: medium

Completes: T302

References: William, 2026-12-07: "a feedback box that takes my latest keyboard entries, mouse movement, a screenshot
of the app and text from me so we can make troubleshooting faster". Today he describes a fault in chat and an agent
guesses at the steps (this afternoon: "Enter on a dimension box does nothing", found by reading code). G03, G07,
P25 (scratch), A44 (the journal lives in the model).

Touches: viewport/feedback.gd (new), tools/job.py, viewport/main.gd, viewport/menus.gd, viewport/ui.gd, viewport/keys.gd,
viewport/tests/quick/feedback.gd (new), viewport/CLAUDE.md, tools/READ_WILLIAMS_FEEDBACK.py (new), docs/integrator.md,
docs/handoff/H366-feedback-box.md.

Request:
1. Record, always, in memory only (no file until he sends): the last 60 s or 300 key presses (key, modifiers,
   whether a text box had focus, tool at the time) and the mouse path at ~20 samples a second plus every button
   press, release and wheel step (screen position, the hovered board and face if cheap), in `viewport/feedback.gd`
   (`m.feedback`), fed from main's `_input` before anything else takes the event. Keep it cheap: a ring buffer;
   check with the perf test that frame time doesn't move.
2. Open the box: Help > Send feedback… (make a Help menu if there is none), a toolbar button at the right end, and
   a key (propose one; F1 or ⌘⇧F if free). Freeze the buffers and take the screenshot the moment it opens, before
   the box itself is drawn, so the picture shows what he was looking at. The box: a text field (Return adds a line,
   ⌘Return or a Send button sends), the screenshot as a thumbnail, and a line saying what will be saved. Esc
   cancels and drops it.
3. Send saves a folder `~/Documents/Napkin/Feedback/<YYYY-MM-DD HHMMSS>/` holding: note.txt (his words),
   screenshot.png (the window), input.json (keys and mouse, times relative to Send), state.json (tool, selection,
   context, open panel, units, model path, window size, app and worker hashes), the last 40 ops of the journal, the
   tail of worker.log and the Godot log, and any rejection or mismatch notes from this session. Nothing leaves the
   Mac. The status bar says where it went.
4. tools/READ_WILLIAMS_FEEDBACK.py: lists the bundles (newest first, with the first line of each note), and for
   one prints the note, a plain-English replay of the last 20 s ("pressed R, dragged from (412,300) to
   (600,410) over b3's top face, typed 150, Return in the X size box ...") and the paths of the screenshot and logs.
   Add a line to docs/integrator.md: when William says he sent feedback, read the newest bundle first.
5. Picked up with the worker feedback (P102, replacing P101): READ_WILLIAMS_FEEDBACK.py marks a bundle read (a
   `read` file in its folder). `queue_feedback_digest` (tools/job.py ~1516) also lists every unread bundle in the
   digest brief it writes, with a step telling its worker to read each with the tool, reproduce it, make the P22
   fix if it is one, else write a To-do and ask William (job.py wait). The bundles are marked read when the digest
   merges, as the worker entries are. Bundles don't trigger a digest on their own: no separate timer.
6. Quick-test step (`tests/quick/feedback.gd`): press keys and move the cursor, open the box, type a note, Send to a
   test folder; check every file is there, the note matches, the keys are in order, and the screenshot is the
   window's size. Run READ_WILLIAMS_FEEDBACK.py on it in a tools test.
7. Ask William (job.py wait) only if a choice above doesn't fit; say which you chose for the key in your Result.

Result line: commit; tests; where the bundle goes and how to open the box.

Kind: build

### Response (Gemini, `gemini/h366-feedback-box`)

- **In-memory ring buffers (`viewport/feedback.gd`, `m.feedback`):** Records up to 60 s or 300 key presses (key, keycode, char, modifiers, text focus + box name, tool) and ~20 Hz mouse motion plus button presses, releases, and wheel steps (with hovered board and face normal when over the 3D view), fed from `main.gd` `_input` before anything else takes the event.
- **Open, screenshot, dialog, and cancel/send:** `Help > Send feedback…`, the right-end `Feedback` toolbar button (`viewport/icons/feedback.svg`, `feedback_dark.svg`), or `⌘⇧F` freezes the buffers and captures the viewport screenshot before showing the dialog (`TextEdit` where `Return` adds a line and `⌘Return` or `Send` saves; `Esc` cancels and drops it).
- **Saved bundle:** Writes `~/Documents/Napkin/Feedback/<YYYY-MM-DD HHMMSS>/` with `note.txt`, `screenshot.png`, `input.json` (times relative to Send), `state.json`, `ops.json` (last 40 ops), `worker.log`, `godot.log`, and `session_notes.json` (session rejections and mismatches), and reports the folder in the status bar.
- **Reader & digest pickup:** `tools/READ_WILLIAMS_FEEDBACK.py` lists bundles newest-first, prints a bundle's note, state, plain-English 20 s replay, and file paths, and marks it `read`. `tools/job.py` `queue_feedback_digest` lists unread bundles in the digest brief and `mark_digested_feedback` marks them `read` on merge. Documented in `docs/integrator.md` and `viewport/CLAUDE.md`.
- **Changed from the brief:**
  - Added `viewport/icons/feedback.svg` and `viewport/icons/feedback_dark.svg`, and added `"Feedback"` to `viewport/tests/quick/registry.gd` (P73: `registry.gd` checks that every toolbar button has an SVG icon and pins the fixed toolbar button labels).
  - Updated `viewport/tests/quick/models.gd` to include `"Help"` in the expected native menus list (P73).
  - Added `tools/test_read_williams_feedback.py` as the tools test requested in item 6.

Result: gemini/h366-feedback-box; QUICK 786 passed, 0 failed, all 37 feature suites passed (READ WILLIAMS FEEDBACK TESTS 5/5), perftest 40 boards [57.661, 55.736, 63.714] ms; bundles save to ~/Documents/Napkin/Feedback/<YYYY-MM-DD HHMMSS>/ and open via Help > Send feedback…, the toolbar Feedback button, or ⌘⇧F.
