### H569 — Redesign Model history panel layout (ask William for sketch first)

Author: gemini | Date: 2026-12-13 | Status: queued (waits for William's drawing, T371) | For: either
Kind: feature
References: William bundle 2026-12-13 222510.
Touches: viewport/model_history_panel.gd, viewport/tests/quick/model_history_panel.gd

Request:
In bundle `2026-12-13 222510` (with `markup.png`), William says:
"some work needs to be done on how the history looks; when you go to do this job get me to draw you a picture of what I'm thinking".
1. Before writing code, run `python3 tools/job.py wait --ask "<question>"` asking William to draw/share the picture of how he wants the Model history panel to look.
2. Implement the layout improvements in `viewport/model_history_panel.gd` and update `viewport/tests/quick/model_history_panel.gd`.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`.
