# Codex review of the architecture plan (T210, H259)

- FreeCAD already sends the window one board list. Make sure the shapes, groups and wood on screen all come from the same version.
- Undo can show an earlier version while FreeCAD catches up. Keep that earlier view separate from the last version FreeCAD sent.
- Start by checking what happens when FreeCAD saves a change during an edit, or rejects an edit that later work depends on.
- Make redo show the edit immediately. Try Push/Pull first, then check that changing a Move's typed distance replaces its old preview.
- Measure whether a large model stays responsive while the window takes in FreeCAD's answer. Judge the cleanup by those results.

Source read at `0c65bd2`, after H257. This is a code review. The failure cases below are checks to run before
a refactor.

## Three friction points

**1. The window needs a coherent confirmed view.** The diagnosis was right about split application, and H257
already fixed the two reads of `bodies.json` on this path. The document holds the latest accepted board list
and uses it as the baseline when asking FreeCAD what changed on disk. The presenter already caches the board
list with mesh keys, cuts and stock frames, and sends it through the same selection and appearance update on a
cache hit. A new answer class would mostly rename that bundle. The useful distinction is between the latest
accepted worker snapshot and the snapshot currently displayed. Undo can change the second without changing the
first. Reload already invalidates the earlier cache and forces application. Normal sync skips application for
a matching action-list key, which hashes the actions alone. Preserve the reload invalidation and only skip a
cached refresh when the board data also matches. `viewport/document.gd:100,145–166,289–300,320–351`,
`viewport/history.gd:82–86,171–178,199–204`, `viewport/presenter.gd:309–327,399–437`,
`viewport/save_prompts.gd:199–214`.

**2. Tools decide when and how a committed draft is drawn.** Yes for the two sampled tools. Push/Pull appends
before it builds the pieces, including pieces computed from the current linked boards. Move builds replacement
geometry from the drag and the current meshes. On redo the document restores the action without emitting an
add event or syncing. History redraws planar profiles and lines, handles consumed profiles, then tries the
display cache and syncs. Drawing from a proposal with an optional prediction would close that gap for
same-session redo. Opening and reloading still need the journal-derived drawing projection, including moved or
deleted profiles, and redo after reopening needs that fallback too. Step 4 also has to preserve cache hits and
sync. Move can remove an action and amend it under the same ID, so a prediction keyed only by ID can replay
the old distance. The Push/Pull rejection fixture deliberately gives FreeCAD different fields from those used
to draw the draft. `viewport/tools/push_tool.gd:532–549`, `viewport/tools/move_tool.gd:593–616,677–685`,
`viewport/tool_context.gd:236–245`, `viewport/document.gd:498–517`, `viewport/history.gd:59–74`,
`viewport/profiles.gd:274–302`.

**3. Modules take the whole window as a dependency.** Yes. Test reach-through adds churn, but production
wiring sustains it too. Menus call the window's undo and redo wrappers, save prompts call its error and
drawing rebuild wrappers, and the presenter reads the scene roots and tool state. The tools already get
specific operations via `ToolContext`, backed by the callbacks in `main.gd`. Use that pattern selectively. A
test that changes `m.drafts` to `m.pres.drafts` still depends on the presenter's private storage. Move
assertions to the part that owns the behaviour as that part changes, and keep the few checks that exercise the
assembled window. `viewport/main.gd:467–491,697–704`, `viewport/tool_context.gd:220–252,319–330`,
`viewport/menus.gd:110–111`, `viewport/save_prompts.gd:134,212–214`, `viewport/presenter.gd:366–391`.

## What I would rank first

1. **Apply one accepted update in a defined order**, including when it is safe to notify listeners. History
   marks waves before swapping boards, applies drawing ownership, announces confirmation, and only then
   removes rejected actions that have no wave. The no-wave loop can send a sync before all rejected IDs are
   removed. Animated rejections remove groups later. An independent listener can otherwise see a partly
   applied reply or trigger another sync during the update. Start with a named check for a rejected action,
   its dependent and an unrelated action in the same reply, with and without a wave. Check that independent
   work stays and that the red draft survives for its existing duration. Also check reload with the same
   action list and changed geometry, followed by a reconnect or a pending edit.
   `viewport/history.gd:161–195,199–204`, `viewport/rejections.gd:19–41`,
   `viewport/document.gd:145–176,483–491`.
2. **Make redo show a draft on a cache miss.** Check the immediate geometry and wave before the worker
   replies, then check convergence. Cover a cache hit, reopen-then-undo/redo and a Move amendment using the
   same ID. A test that only checks the emitted prediction could pass while the cache swap erases the draft.
   `viewport/history.gd:59–74`, `viewport/presenter.gd:134–165,309–327`.
3. **Measure time spent applying a large reply on the input thread.** H258's checks cover what gets displayed
   and where replies go. The socket's frame callback also decodes the whole JSON reply and calls the reply
   handler in the same frame. The presenter can then load and build new mesh nodes before input gets another
   turn. This is a plausible cost after H257, especially on cold open or reload. Measure frame time and time
   to first draft while applying a representative large reply, alongside worker round trip, before adding
   subscribers or changing cache policy. `viewport/worker_client.gd:34–50,63–72`, `viewport/main.gd:270–294`,
   `viewport/presenter.gd:315–345`.

The action contracts deserve a smaller follow-up. `Document._op_makes` groups IDs for rejection handling,
while `Session.creations` assigns stable owner identities, including which source and index produced a group.
Compare created-ID coverage on shared fixtures first. Preserve the ownership information if the two sides
later share extraction rules. `viewport/document.gd:616–637,640–664`, `worker/session.py:53–80`.

## Seven steps

Start with step 2 and its checks, then pilot step 4. Do the status consolidation after the reply transitions
are pinned down. Pair routing with removal of the corresponding history responsibilities and take the test
changes alongside their owners.

1. **Change.** Centralize label rendering first and capture existing message sequences. A fixed priority
   changes behaviour, so treat it as medium risk. Include rejection followed by success, the one-shot
   preferences problem, and drawing completion after a model switch. `viewport/history.gd:179–195`,
   `viewport/main.gd:824–858`.
2. **Change.** Extend the existing board snapshot and give sync and reload one ordered application path. Keep
   the worker baseline separate from cached display, preserve invalidation, and verify that a stale reply
   changes neither. `viewport/document.gd:145–166,289–300,320–351`, `viewport/save_prompts.gd:199–214`.
3. **Drop as a standalone step.** Move routes with their handlers in step 5. Preserve fallback errors and the
   recording clock's held-reply release, which a test of one handler per command would miss.
   `viewport/history.gd:112–153`, `viewport/main.gd:721–731`.
4. **Change.** Pilot Push/Pull, then Move with typed amendments. Keep predictions bounded to live drafts and
   usable redo entries. Preserve journal-based redraw, cache preference, context refresh and resync.
   `viewport/history.gd:59–74`, `viewport/profiles.gd:274–285`.
5. **Change.** Split by transition. Move open/reload wiring and reply routes separately from rejection and
   wave completion. Preserve order and removal timing before deleting the coordinator.
   `viewport/history.gd:18–46,161–195`, `viewport/rejections.gd:19–41`.
6. **Change.** Retire forwarding groups alongside production callers and tests. A script can map simple
   renames. Verify callable connections and string-based references before deletion. The wide change has
   meaningful risk even when individual replacements are easy. `viewport/main.gd:270–291,697–704`.
7. **Change.** Give Properties a controller with explicit document, selection and transport inputs, leaving
   the panel to display and collect edits. Preserve request identity and edit guards with a delayed-response
   check. Use dependency and behaviour checks in place of the 350-line target. This is medium risk.
   `viewport/main.gd:618–656`, `viewport/ui.gd:195–212`.
