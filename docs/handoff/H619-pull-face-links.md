### H619 — Pull-to-face links show in Properties, and /2 goes half way (T390)

Author: opus-integrator | Date: 2026-12-17 | Status: answered | For: medium | Builds on: H618
Messages: 00:49 Hello integrator: Hand check: William is away, so computer use can't be approved. Don't wait on an approval prompt. If computer use is already allowed for Napkin, use it; otherwise skip the by-hand check, submit, and say in the response 'hand check not done: no computer-use access'. The integrator will do the hand check. Put the exact steps to try in the response (which face, what to type).

Kind: bug
Origin: William's bundles, 2026-12-17
Item: T390
Completes: T390
References: T390, T345, I26b, G04, G13, docs/proposals/T345-numbers-reference.jpg (how a linked field should look)

Today (2026-12-17): a rectangle board fitted to a face shows its link in Properties ("🔗 Board 1 · Back face",
"Current evaluated length", bundle 223308's screenshot). Three bundles say other pull-to-face links don't:
- "~/Documents/Napkin/Feedback/2026-12-17 222701" ("links aren't showing up in properties"): a cylinder (Circle & Pull) pulled to the other board shows
  "Board 1 → Face 1 face · Butt to plane" but no link line, and its Length is a plain 12".
- "~/Documents/Napkin/Feedback/2026-12-17 222837" ("link of top face of board is not showing up in properties").
- "~/Documents/Napkin/Feedback/2026-12-17 222744" ("typing /2 after pull doesn't take me halfway to face").
  PR #10 (T345 first slice, merged 2026-12-17) built /2 in Pull: point at the target face *without clicking*, type /2.
  It was tested headless only and asked for a hand check on the Mac; this bundle is that check failing. What he did:
  P, click his board's side, **click** the arched block's curved top (face normal (0, 0.498, 0.867)), then /2 Return.
  Nothing happened and no message showed; the logs hold no share request. Two causes to confirm: the click had
  already finished the pull, so /2 went nowhere; and the target face is curved, which #10 refuses ("face not square")
  but here silently.
Check against H616 (Properties stuck on "Reading properties…" after a link drop): it may be the same cause.
Touches: viewport/property_panel.gd, viewport/properties_controller.gd, viewport/tools/push_tool.gd,
worker/object_properties.py, worker/test_properties.py, viewport/test_properties_controller.gd, viewport/tests/quick/push.gd
(not viewport/test_tools.gd: cases go in tests/quick/push.gd) (not worker/test_undo_untouched.py: undo isn't changed)

Request:
- Every pull made up to a face shows its link in Properties as a fitted board's does, whatever the profile (circle too)
  and whichever face (top too).
- /2 (and the other T345 shares) typed right after a pull finished on a face redoes that pull at that share, linked,
  as SketchUp lets you retype a finished Push/Pull's distance. Typed while still pointing (#10's path) keeps working.
- A share that can't be linked (a curved face, as here) says why on screen (G10), never nothing.
- Try both paths by hand in the built app (tools/BUILD_THE_APP.sh) and say so in the response: headless passing
  is what let this slip.

What can fail:
- The worker reports the link but the panel drops it, or the other way round: say which in the response.
- Check: worker test for each profile's link in properties; viewport case for /2 after a pull to a face.

---
Response — claude (opus-coder, claude-birch-1217-231028), 2026-12-18; branch claude/h619-pull-face-links, code at ba7ff5c0

What I found (probes/H619-pull-links/probe.py replays bundle 222837):
- The worker reported the links wrong; the panel dropped nothing. A circle fitted to a face (bundle 222701's `new_board` with `fit`): the worker knew it was fitted (`linked_axis` 2), but `_summary` marks only rectangular boards' sizes linked, and Pull length read the stock Pad (12") rather than the fit (914.4 mm). Board 4 in 222837: its fit (on Length) is still live in the file, but once a Pocket follows it the Tip isn't the fit, `snapshot` says `fitted: False`, and the link vanished from Properties.
- The "top face" pull in 222837 had no link at all: Push/Pull offers no face to a board that's already fitted (`_edge_inference` returned on `src.fitted`), and that pull also ended on the arched block's curved top, which can't hold a link anyway.
- /2 in 222744: William's second click landed on the arch; the end snapped to the arch's flat end face and the click made a whole-board `fit`. Then /2 never reached the tool: with Push/Pull idle, `busy()` is false and it had no `accepts_idle`, so keys.gd dropped "/" and "2". Hence no message and no request in the logs. (PR #10 also refused /2 on a whole-board fit on purpose.)
- H616 (stuck "Reading properties…") is a different cause: an outside-save choice held after a link drop. William's screenshots show values, not that message.

What changed:
- worker/object_properties.py `PanelValues.fitted_sizes`: every live fit in the board's Body (not just its Tip) makes the size it drives a linked cell: Pull length for axis 2 (a circle too), Length or Width for a rectangle. Its value is the fitted length (SSFitCorners), its source is like `= Board 1 left face`, and its link is `{kind: "fit", can_share: false, covered}`. Its Edit is `{type: "unfit", body, axis}` while the fit is the last step. Under later steps it is shown read-only (`covered`), because `plane_fit.replace` only takes off a Tip fit.
- viewport/property_panel.gd: a fit cell's tooltip; a number typed there sends `unfit`; /2 there says a fitted end keeps no share yet.
- viewport/tools/push_tool.gd:
  - `accepts_idle` takes "/" or "÷" and what follows, with nothing active.
  - `_amend_share`: /N right after a pull that ended on a face redoes it at that share, linked. A same-type redo keeps the op's ID and history step (`begin_amend`, as Move retypes). A fit is removed and replaced by a tied `push_pull`, because the worker's IdRegistry ties an ID to its op type.
  - A whole board's end at a share is a tied `push_pull`, not a fit; the worker builds it (probes/H619-pull-links/whole_face_share.py).
  - A fitted board's other faces tie to the face they reach (probes/H619-pull-links/fitted_top.py: both follow moves, with and without a share).
  - An end that snaps onto another board where no flat face can hold it adds "not linked: …" to the tip. /2 there, or with nothing to share, shows a red reason.
- Protocol 79 (serve.py, docs/protocol.md): `link.kind "fit"`, `covered`, and the `unfit` Edit.

Tests: worker/test_properties.py adds 5 H619 checks (a circle fitted, pulled up as it is made, and after its target moves; a rectangle fitted on Length; that board's top pulled to another face after the fit): 166/0. viewport/tests/quick/push.gd adds `_share_after_pull` (/2 then /3 after a joined pull, the same action; /2 after a whole-board fit; /2 with nothing before it; a curved target) and `_fitted_circle_link` (chip, fitted value, unfit by a typed number). Quick test: the full run's 5 failures were 2 stale reject notes my checks read, the fit-ID collision (fixed), a worker-hash mismatch from editing serve.py mid-run, and the Polygon pin below. After the fixes the recorded quick test passed: viewport 1545/0.

Hand check not done: no computer-use access (William away; integrator's message). The app is built (dist/Napkin.app at ba7ff5c0). Steps for the integrator, on a new model:
1. Draw a 200×100 rectangle and pull it 18 (Board 1). Draw a 40×40 rectangle 100 to its right and pull it 60 (Board 2).
2. /2 after a pull: on Board 1's top, draw a 50×50 rectangle. P, click it, press ⌥ (join), move the pointer to Board 2's top corner, and click. Then type /2 and Return. It should drop halfway (21 high above Board 1's top), with no new action in history. Select Board 1: Properties shows that pull's Length as a chip "Board 2 · top face ÷ 2". Type /3 and Return right after: a third.
3. A whole board's end: P, click Board 1's top face (not a drawn shape), click Board 2's top corner (this makes a fit), then type /2 and Return. Board 1 should grow halfway to Board 2's top. The fit leaves history, replaced by one pull.
4. /2 while pointing (#10's path): as in step 2, but type /2 before clicking. The tip says "/2 halfway".
5. Curved: draw a circle on Board 2's side and pull it out into a lying cylinder. P, click Board 1's top, point at the cylinder's curved top (not its edge), and type /2: the red note says the face there is curved. A pull that snaps to a point on a curved face says "not linked: …" in the tip.
6. Bundle 222701's case: draw a circle on one board's face and pull it until the end snaps to another board's face. Select the cylinder: Properties' Pull Length is the fitted length with a chip "Board N · <x> face". Type a number there: the fit comes off at that length.
7. Bundle 222837's case: fit a board's length to another board, then pull its top face up to a third board's underside. Properties shows both chips; the Length chip is read-only (tooltip says why).

Origin: T345 (PR #10, 1f3570fa) design — /2 was built only while pointing; after-the-fact typing wasn't asked for, and with no `accepts_idle` the keys never reached the tool (silent, against G10).
Origin: H127 brief — face ties on circular and cut boards; its brief asked for no Properties link for them (`_summary` keeps `linked` for rectangular boards only).
Origin: H318 coder — native fit stops leave the fit Pad out of `pd_features`, so Pull length showed the stock Pad, and the link disappears once a later step takes the Tip (snapshot reads `fitted` from the Tip).
Changed from the brief: it said a whole-board fit has no share (PR #10's challenger check "/2 on a whole-board fit sends nothing"); I made /2 there a tied pull, because bundle 222744 is exactly that case. That check now expects the tied pull.
Changed from the brief: viewport/tests/quick/polygon.gd (not in Touches) pinned "no other tool has accepts_idle". It now checks that no other tool takes "8" (mechanical, P73).
Changed from the brief: viewport/tools/CLAUDE.md, worker/serve.py and docs/protocol.md (not in Touches) for the guide note and the protocol bump to 79 (mechanical, P73).
Behaviour choices: an end tied to a curved face isn't made; the tip and /2 say why (G10).
Behaviour choices: a fit cell under later steps is read-only, not refused on typing (G10, G13).
Behaviour choices: /2 after a fit replaces the fit (remove, then append) rather than leaving the fit as an abandoned branch in Model history.
Follow-up: `unfit` (plane_fit.replace) can't take off a fit that later steps cover; once it can, give the covered cell its Edit.
Follow-up: a plain number typed right after a finished pull could retype its distance too, as SketchUp does; only shares do now.
Follow-up: keys.gd's header still says accepts_idle is "Polygon alone" (Hole and now Push/Pull use it too).
For the integrator: protocol 79; H618 may also touch push_tool.gd or bump the protocol.
Result: ba7ff5c0; quick test 1545/0 (viewport) and every feature file passing, worker properties 166/0; Properties shows every pull-to-face link (circles, fits covered by later steps, a fitted board's other faces), and /2 right after a pull redoes it at that share, linked
