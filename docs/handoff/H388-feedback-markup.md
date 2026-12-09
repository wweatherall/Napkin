### H388 — Mark up the screenshot in the feedback box: draw on it to circle what you mean

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Kind: feature (viewport UI)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William, 2026-12-08: "a way to markup the screenshot in the feedback dialog. So I can circle an item. That
should help with ambiguity." (H386 had to guess whether "the fillet needs a larger circle" meant the toolbar icon or
the draft.) The feedback box is H366: viewport/feedback.gd (`open` captures the image into `_snapshot.image` and shows
it in `_thumb`; `send` writes `screenshot.png` at ~line 196); its quick test is viewport/tests/quick/feedback.gd;
tools/READ_WILLIAMS_FEEDBACK.py prints a bundle.

Touches: viewport/feedback.gd, viewport/tests/quick/feedback.gd, tools/READ_WILLIAMS_FEEDBACK.py

Request:
1. Make the screenshot in the dialog a drawing surface: drag on it to draw a freehand stroke, like a pen on Mac
   Markup. Show it large enough to circle one edge (at least 520 px wide, aspect kept), since circling a small thing
   on a thumbnail is the whole point.
2. Strokes are about 3 px wide in magenta (#FF2D95), so they don't take one of G07's meanings (violet cuts, red
   rejects, amber new) or I85's (blue selected, teal linked). Cmd-Z in the dialog takes back the last stroke while the
   note field isn't using it (if the text field has focus and has its own undo, a small "Undo mark" / "Clear marks"
   pair of buttons is enough; say which you chose).
3. Send keeps `screenshot.png` exactly as captured and, when there are marks, also writes `markup.png`: the full-size
   screenshot with the strokes drawn on, scaled from the preview to the image's size, so a reader sees the marks over
   the real pixels. No marks means no markup.png.
4. READ_WILLIAMS_FEEDBACK.py names `markup.png` when it is there ("Markup: <path>") so a digest job looks at it first.
5. Typing the note, Return/Send and Esc behave as today (G13: nothing he already uses changes). Drawing must not
   reach the model behind the dialog.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; in viewport/tests/quick/feedback.gd, a step that drags a stroke on the preview,
sends, and checks markup.png exists at the screenshot's size with marked pixels where the stroke was and
screenshot.png is unchanged; and a step that sends with no marks and checks no markup.png. Include a light and a dark
`--shots` image of the dialog with a circle drawn.

#### Response (Gemini, 2026-12-08)

Branch: `gemini/h388-feedback-markup` | Commit: `3df9bbcf`

Implemented screenshot markup in the feedback dialog:
- `viewport/feedback.gd`: enlarged the screenshot preview (`PREVIEW_MIN_WIDTH := 540.0`, aspect kept) with a `FeedbackMarkupCanvas` overlay supporting freehand 3 px magenta (`#FF2D95`) strokes (`_strokes` stored in normalized `[0..1]` coords). Added both `"Undo mark"` / `"Clear marks"` buttons and `Cmd-Z` support (when `_canvas` has focus, or when `_text` has focus and `!_text.has_undo()`). `send()` keeps `screenshot.png` untouched and writes `markup.png` at full screenshot resolution when marks exist; `open()` and `cancel()` clear strokes; drawing events are consumed on `_canvas` and never reach the model.
- `tools/READ_WILLIAMS_FEEDBACK.py`: prints `Markup: <path>` near the top of `print_bundle` when `markup.png` exists and lists `markup.png` first under `Files:`.
- `viewport/tests/quick/feedback.gd`: added checks verifying no `markup.png` when sent with no marks, preview width `>= 520` px with aspect kept, dragging a circle on `_canvas` without changing `doc.ops`, `Cmd+Z` undo, `markup.png` written at full size with magenta pixels while `screenshot.png` is unchanged, and `--shots` capture (`feedback_markup`).

Light & dark `--shots`: `scratch/shots_light/vp2/feedback_markup.png`, `scratch/shots_dark/vp2/feedback_markup.png`.

Result: `python3 tools/test_read_williams_feedback.py` passed (`5 passed, 0 failed`); `quicktest.sh --only=feedback --shots=scratch/shots_light` passed (`QUICK 922 passed, 0 failed in 75.4 s`, all dense feature suites passed); `quicktest.sh --dark --only=feedback --shots=scratch/shots_dark` passed (`QUICK 922 passed, 0 failed in 29.9 s`, all dense feature suites passed).
