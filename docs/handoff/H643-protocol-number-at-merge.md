### H643 — The merge tool numbers the protocol version; the version history is generated (T422)

Author: opus-integrator | Date: 2026-12-19 | Status: open | For: medium | Builds on: H641 | Waits for: H641
Kind: tooling
Item: T422
Completes: T422
References: T422, H282, P20, P44

Today (2026-12-19): a change to a message bumps `PROTOCOL_VERSION` in `worker/serve.py` by hand and adds an entry to
the version history, which is one very long line at the top of `docs/protocol.md` (plus `"protocol":N` in the hello
example and "protocol N" in the field notes). Three PRs merged on 2026-12-18/19 (#20, #22, #25) each took the next
number, so every one conflicted and the integrator renumbered by hand (86, 87, 88). William, 2026-12-19: the merge tool
doing protocol numbers is "beautiful"; for the history, "make sure it doesn't add bloat ... Automate as much as
possible. Delete old methods."
Touches: worker/serve.py, docs/protocol.md, docs/protocol-archive.md, worker/test_protocol_spec.py, worker/test_link_composite.py,
viewport/worker_process.gd, (not comitatus/09_Tools/engine/integrate.py: another repo until H641 lands),
(not comitatus/09_Tools/engine/test_integrate.py: another repo), (not comitatus/09_Tools/engine/NUMBER_A_NEW_ID.py: another repo). Added when it went on the board: tools/protocol_map.py.

Request:
- A job that changes a message marks it with a placeholder (as rulings use `I-new-1`), never a number. The merge
  assigns the next number at merge time, the way it numbers new rulings, and two jobs changing the protocol at once
  never conflict on it. Tests and the worker still run on the branch (pick how: e.g. the branch's value is main's + 1
  until merged; say which in your response).
- The version history: no hand-written line. Generate what's needed from what already exists (the merge knows the job,
  its item and its message changes; git knows the rest), one short entry per version, kept out of the way of the
  protocol reference itself. If a field-level "since protocol N" note adds nothing a reader needs, drop those notes
  instead of numbering them.
- Delete the old method: the manual bump rule in docs/protocol.md and the guides, and the long history line (fold
  what's worth keeping into the generated history or protocol-archive.md).
- Check the window's `MIN_PROTOCOL` logic still works (an older worker is still told apart).
- Tests: two branches both changing the protocol merge one after the other with distinct numbers and no conflict;
  a branch with no protocol change leaves the number alone.
