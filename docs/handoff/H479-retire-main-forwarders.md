### H479 — Window cleanup 3c: main.gd's remaining forwarders retire to their owners

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: medium

Kind: refactor
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T333 (William: "carry on with the migration"); `docs/proposals/architecture-plan.md` Phase 3c; H457 (77
forwarders left, counted with the dependency scanner), H458, H459; H477 (main.gd still changed by a third of app jobs).

Today: main.gd is 1,074 lines with about 77 methods or properties whose body only forwards to another object (H457's
count). Callers (tools via `tool_context.gd`, panels, tests) still go through Main.

Reading path: `docs/proposals/architecture-plan.md` (3c) → `python3 tools/dependency_map.py callers viewport/main.gd:<name>`
→ `viewport/tool_context.gd` (the allowlist and its test) → `viewport/main.gd`.

Touches: viewport/main.gd, viewport/tool_context.gd, viewport/test_tool_context.gd, viewport/tests/harness.gd,
viewport/ui.gd, viewport/menus.gd, docs/dependency-map.md (not other readers of a forwarder: the table in step 1 finds them; ask with job.py wait --scope)

Request:
1. List the forwarders with their readers and owner (a table in your response). Retire each one whose readers can
   name the owner directly: point them there and delete it. Tests that name Main change to name the owner (3c: no big
   rename script; one owner at a time, committed separately).
2. A forwarder that must stay (a signal hub, a test seam, the tool interface's allowlist): say why in one line.
3. Keep the order of every answer, status and wave step that H264 and 1a pinned.

What can fail:
- The quick gate and the six recorded suites match the claiming commit (Move and Mirror reference differences already
  exist: compare with the claiming commit, not the references).
- `tool_context.gd`'s allowlist test still passes; no tool reaches Main.

Result line: forwarders before and after, main.gd lines before and after, and what stays and why.
