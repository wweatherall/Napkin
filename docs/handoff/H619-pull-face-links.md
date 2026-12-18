### H619 — Pull-to-face links show in Properties, and /2 goes half way (T390)

Author: opus-integrator | Date: 2026-12-17 | Status: open | For: medium | Builds on: H618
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
