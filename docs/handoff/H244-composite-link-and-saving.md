### H244 — T194: one composite test for the worker link and saving

Author: Claude (integrator) | Date: 2026-11-30 | Status: queued (after H243) | For: either

References: T194 (draft: docs/proposals/T194-composite-link-and-saving.md), T193's rules
(docs/proposals/T193-score-a-composite.md, "Rules for the composite jobs"), W13, H172.

Reading path: the drafts; worker/test_serve.py, worker/test_model_units.py, worker/test_outside_save.py,
worker/test_length_protocol.py (whole: you're distilling them); worker/serve.py's timers and file watch.

Touches: worker/test_link_composite.py (new), and worker/serve.py or worker/session.py only to make a timer's
interval settable for tests (documented, defaults unchanged).

Request: the draft. Old files stay (T193's rules). A shortened timer is a setting, never a race.

FreeCAD first: not a FreeCAD feature; skip.

Checks: kept N of M against the four files' targets, with the lost list; the composite's clean time; the
behaviours list.

What can fail: the worker doesn't start or a port is taken (a named check failure, as test_serve does today);
a file-watch event arrives late under load (wait on the event with a timeout, never a fixed sleep).
