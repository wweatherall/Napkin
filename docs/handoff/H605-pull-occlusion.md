### H605 — See and snap through occluding boards during Push/Pull (T378)

Author: cedar | Date: 2026-12-16 | Status: queued (after H600, H602) | For: large
Kind: feature
Item: T378
Completes: T378
References: T378, H600, H602, G04
Brief effort: files_read=4 questions=0 revisions=0 full=true

Today (2026-12-16): William wants partly transparent blockers so hidden snap targets become discoverable and usable while pushing and pulling.
Reading path: viewport/tools/push_tool.gd _push_drag and _snap_to_face_behind, viewport/board_view.gd, viewport/presenter.gd and viewport/tool_context.gd. Trace candidate picking and preview cleanup after H600.
Touches: viewport/tools/push_tool.gd, viewport/board_view.gd, viewport/presenter.gd, viewport/tool_context.gd, viewport/tests/quick/push.gd

Request:
- Put temporary fading and restoration behind the existing view capability. Push/Pull supplies the gesture geometry and exclusions and keeps its own snap policy. The implementation must work without importing Push/Pull or inspecting its private state. Reuse existing visibility helpers. Show how a second tool could call it without wiring up another consumer now. Report production line changes separately from tests and remove duplication wherever possible.
- During active Push/Pull only, partially fade intervening objects that obscure plausible targets along the working direction. Leave enough outline/context to understand the assembly. Keep unrelated objects, working geometry and target legible. Update as pointer, view or direction changes. Make the revealed target selectable and clearly show the winning snap before commit. Preserve ordinary visible snaps, numeric distances and H600 link semantics.
- Use temporary display state. Restore exact prior appearance on loss of occlusion, completion, cancellation, tool switch and model changes. Respect hidden objects and existing transparency. No extra model operations or undo steps.

What can fail:
- A blocker still wins picking, or a hidden board attracts a snap. Check: viewport/tests/quick/push.gd use staggered boards, multiple blockers and a hidden control. Demonstrate the chosen target and final depth for push and pull.
- Shared materials leak fading to other instances. Check: viewport/tests/quick/push.gd verify unaffected siblings and restoration after Escape and commit.

Checks: Provide repeatable before/during/after views or a short reproduction with measured snap results. Exercise a clear sightline and an orbit during the gesture.
