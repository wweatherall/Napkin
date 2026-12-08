### H366 — Feedback box: William's note plus what just happened, in one saved bundle

Author: Claude (integrator) | Date: 2026-12-07 | Status: open | For: medium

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
5. Picked up automatically (P101): READ_WILLIAMS_FEEDBACK.py marks a bundle read (a `read` file in its folder). The
   hopper, on each pass, finds a bundle unread 30 minutes (`FEEDBACK_PICKUP_MIN`) after Send and queues one small
   triage job per bundle, the way `queue_feedback_digest` does for worker feedback (tools/job.py ~1516): the brief
   names the bundle folder and asks the worker to read it with the tool, reproduce it, make the P22 fix if it is
   one, else write a To-do and ask William (job.py wait). The hopper marks the bundle read when it queues the job.
6. Quick-test step (`tests/quick/feedback.gd`): press keys and move the cursor, open the box, type a note, Send to a
   test folder; check every file is there, the note matches, the keys are in order, and the screenshot is the
   window's size. Run READ_WILLIAMS_FEEDBACK.py on it in a tools test.
7. Ask William (job.py wait) only if a choice above doesn't fit; say which you chose for the key in your Result.

Result line: commit; tests; where the bundle goes and how to open the box.

Kind: build
