# Shop Sketch decision archive

The history half of the decision log (P23): an index of superseded rulings (whose files stay in
`03_Past_Decisions/rulings/<ID>.md`, P01: never deleted), decided questions, done Work list items, and the Details
of those Q/T rows. Same IDs as [decision-log.md](decision-log.md); `tools/sort_decision_log.py` keeps the index
in sync and moves Decided/Done Q/T rows here. Read a ruling with `python3 tools/log.py show I34` (or open
`03_Past_Decisions/rulings/I34.md`).

## Superseded decisions

Kept for history (P01: never deleted). Each names the decision that replaced it.

| ID | Decision | Status |
|---|---|---|
| A01 | The op log (oplog/0.1 JSON) is the source of truth. | Superseded |
| A04 | Each board is its own Part solid (not a PartDesign Body). | Superseded |
| A06a | Prototype the front end as a Blender add-on. | Superseded |
| A11 | Editing a mirrored copy edits its original (mirrored back), so both stay identical, lik... | Superseded |
| A22 | A board is an App::Part container holding its feature chain: Part::Plane (the rectangle... | Superseded |
| A22b | A board is an App::Part container: Part::Plane (the rectangle) → Part::Extrusion (the p... | Superseded |
| A22c | As A22b, but copies of boards are linked: a Move-copy or array is a linked instance, so... | Superseded |
| A24 | Autosave is atomic (write a copy, then swap it in) and waits for a ¼-second pause in yo... | Superseded |
| A32 | Saving the model and its journal as one generation: the previous complete pair is kept ... | Superseded |
| A33 | Split geometry presentation (drafts, confirmed boards, highlights, waves, caches) and s... | Superseded |
| A37 | Opening a model whose file and journal don't match: the newest file on disk is the mode... | Superseded |
| A38 | When Shop Sketch takes in a FreeCAD edit (opening a file changed outside it, or reloadi... | Superseded |
| A42 | One file per model: everything Napkin keeps about a model (its edit history and results... | Superseded |
| A46 | A board's Placement is where it is: the board (or its copy) holds its position in the m... | Superseded |
| A49 | Pulling a shape drawn on a board's face out of it makes, by default, a component holdin... | Superseded |
| A50 | When a shape is pulled off the face of a linked board, every copy of that board gains t... | Superseded |
| A53 | Pulling a shape drawn on a board's face out of it adds to that board's own solid by def... | Superseded |
| A72 | When Napkin has unsaved actions and FreeCAD saves the same file, FreeCAD's save becomes... | Superseded |
| G07 | One meaning per colour: violet cuts, red rejects, amber is new; nothing else uses them ... | Superseded |
| G11 | Nothing rests on memory: every decision is logged, every behaviour has a named test, an... | Superseded |
| G15 | Nothing rests on memory: every decision is logged, every behaviour of the app has a nam... | Superseded |
| G16 | One meaning per colour: blue is selected, teal is linked, graphite is a 2D drawing, vio... | Superseded |
| I03 | Snapping: corners within 14 px, otherwise a 10 mm grid (G toggles). | Superseded |
| I04 | A rectangle on the ground makes a new board. | Superseded |
| I04b | A profile drawn on an existing part's surface joins that part by default when extruded. | Superseded |
| I07 | Cut previews are violet. | Superseded |
| I07a | Cut previews shown in red. | Superseded |
| I12 | Mirror tool (M), after FreeCAD's Part Mirror: click a board; the plane starts parallel ... | Superseded |
| I12b | Mirror is Shift+M (M is Move). | Superseded |
| I12c | No separate Mirror tool: in Move, tap Shift to toggle mirror (as Option toggles copy). | Superseded |
| I13 | A typed mirror distance means: how far the plane sits past the board's outer face on th... | Superseded |
| I17 | A free move slides on the horizontal plane through the grab point. | Superseded |
| I26 | Extrude-to-face relationships persist: a push made up to a target face follows that fac... | Superseded |
| I26b | A push or cut made up to a face stays tied to that face until you push that same face a... | Superseded |
| I27 | Through-cuts follow relevant face changes: a feature extruded up to, or cut through, a ... | Superseded |
| I29 | A rectangle started with a click ends with the next click; started with a press-and-dra... | Superseded |
| I33 | Turn grain 90° is T, on the board under the cursor (G was already Grid snap). | Superseded |
| I39 | An edge midpoint can link a push to an adjacent face. | Superseded |
| I47 | Copying a whole assembly (from outside it) makes a new assembly holding linked copies o... | Superseded |
| I68 | Automatically created TechDraw drawing pages are deleted after the PDF/SVG drawing is g... | Superseded |
| I72 | A click that starts a Polygon gesture clears side-count digits typed before it and not ... | Superseded |
| I99 | A cut on a board inside a plain assembly group (Edit > Make assembly, Cmd+G) stays on t... | Superseded |
| I120 | In Move, pressing M again cycles Move's modes, as L, A and F do for theirs: Move, Copy,... | Superseded |
| I127 | A hyphen in a typed measurement stays subtraction (I35) unless the user turns on a dash... | Superseded |
| I130 | Chamfer and Fillet have two modes, through and stopped. | Superseded |
| P05 | Interaction principles: immediate and predictable. | Superseded |
| P08 | Small fixes (nothing you'd notice, no protocol / format / boundary / saving change, ~30... | Superseded |
| P09 | The decision log is docs/decision-log.md in the repo, edited directly by whichever agen... | Superseded |
| P10 | Give documentation distinct owners and link rather than repeat: architecture owns bound... | Superseded |
| P11 | Agents work in parallel by files, not topics: each job lists the files it expects to to... | Superseded |
| P12 | One Claude session is the integrator: it keeps the Work list, hands out jobs to other C... | Superseded |
| P13 | One Claude session is the integrator: it keeps the Work list, hands out jobs to other C... | Superseded |
| P18 | The merge gate is tools/gate.sh: the quick test, then the full test, one verdict. | Superseded |
| P27 | A worker session does at most 3 jobs in a row: after job.py done it takes the next Read... | Superseded |
| P28 | ARCHITECTURE.md and docs/protocol.md are the integrator's: a worker doesn't edit them; ... | Superseded |
| P29 | Target agent system separates worker, integrator, architect, dispatcher/time manager, i... | Superseded |
| P30 | The target architect reasons about abstractions and owns the architecture map without r... | Superseded |
| P31 | Workers must supply an abstract structural report explaining how their new code integra... | Superseded |
| P32 | The integrator verifies worker structural reports against implementation as part of its... | Superseded |
| P33 | The target dispatcher/time manager manages agent starting, pausing and waking, and dete... | Superseded |
| P34 | The ideator is William’s partner for exploring ideas; the decision partner reasons thro... | Superseded |
| P35 | The ideator and decision partner primarily consult the architect for technical structur... | Superseded |
| P36 | The architect plans from the map without reading code: it reads ARCHITECTURE.md and the... | Superseded |
| P48 | Trial, from 2026-11-23 for a couple of days: Gemini (neon) is the full integrator in pl... | Superseded |
| P50 | Once T138 is built: each code file carries a one or two sentence description written by... | Superseded |
| P55 | Paths use underscores, and the code base is named after the app: ~/Sites/Organization/0... | Superseded |
| P59 | The first move takes decision-log.md and decision-archive.md into Napkin/02_Past_Decisi... | Superseded |
| P67 | A Work list item goes Open -> On the board (H0NN, ...) when a job naming it is written,... | Superseded |
| P68 | A Work list item is a to-do with a life story: Open -> Picked up (when the integrator t... | Superseded |
| P72 | The structural report (designs P31/P32): at merge, integrate.py works out the structura... | Superseded |
| P76 | While Gemini has 10% or less left of its 5-hour or weekly quota, the hopper gives it no... | Superseded |
| P77 | While Gemini has 10% or less left of its 5-hour or weekly quota, the hopper gives it no... | Superseded |
| P81 | The hopper launches one hopper watcher when it starts: Claude Haiku 5.5 at low effort w... | Superseded |
| P82 | Worker feedback is batched: SUBMIT_JOB.py still records it in docs/worker-feedback.md, ... | Superseded |
| P83 | The hopper gives Codex and Gemini no new job unless more than 15% of both their 5-hour ... | Superseded |
| P94 | During the day a merge runs only what is most useful, and its GUI tests are one short b... | Superseded |
| P101 | William's feedback is picked up automatically: a feedback bundle (H366) no one has read... | Superseded |
| W03a | Hard cell-shaped pigment and per-cell flip timing. | Superseded |
| W04a | Wave starts only after FreeCAD confirms. | Superseded |
| W05a | Edits: pigment ripple only; while waiting, an extra amber ring pulses. | Superseded |
| W07a | Wait at 80% of travel, then 60%, with a small pulse. | Superseded |
| W08a | Breathing also pulsed pigment strength and band width. | Superseded |
| W09a | Front clamped at the hold (speed jumps), then one smoothing stage (speed continuous, ac... | Superseded |

## Decided questions

Questions that have their answer; the Notes say where it went.

| # | Question | Status |
|---|---|---|
| Q2 | Next tool: Move/Copy with "/n" divide. | Decided |
| Q3 | Components and materials UI in the viewport. | Decided |
| Q5 | Switch the Godot renderer to Forward+ (Metal on Mac)? | Decided |
| Q6 | Inference beyond corners and grid: midpoints, on-edge, parallel. | Decided |
| Q7 | What should happen to later ops that depend on a rejected op? | Decided |
| Q9 | Mirrored copies: should copying a component across be able to mirror it? | Decided |
| Q10 | Hidden rectangles: if another board hides your rectangle from the camera, Push/Pull gra... | Decided |
| Q11 | Mirror tool: a plane tool you sweep through the planes, with SketchUp's arrow-key axis ... | Decided |
| Q12 | Mirror across any face's plane (not just the X/Y/Z planes), like FreeCAD lets you? | Decided |
| Q13 | Mirror several boards at once (needs a selection tool). | Decided |
| Q15 | Copies of plain boards are independent; only components stay linked. | Decided |
| Q16 | Use the same snapping (midpoints, edges, inference) in Rectangle and Push/Pull? | Decided |
| Q17 | Open existing FreeCAD files in Shop Sketch. | Decided |
| Q18 | FreeCAD's chained cuts slow down with history: on a board with 32 holes the next hole t... | Decided |
| Q19 | Stage 2: watch the file and merge FreeCAD-side changes, transparently or with a merge r... | Decided |
| Q20 | Combine consecutive edits on a board: back-to-back cuts become one Cut with several cut... | Decided |
| Q22 | Idea to explore: make the change pulse wait until the autosave. | Decided |
| Q23 | Idea to explore: enter a part, like entering a SketchUp component, to inspect or manipu... | Decided |
| Q25 | I26: what detaches an extrude-to-face relationship? | Decided |
| Q26 | I27: how does a through-cut stay through after thickness changes, and how does an expli... | Decided |
| Q27 | What happens when a referenced face disappears or splits? | Decided |
| Q28 | Codex suggestion (not approved): highlight the linked instances an edit will affect bef... | Decided |
| Q29 | Codex suggestion (not approved): keep component geometry linkage independent of array p... | Decided |
| Q30 | Codex suggestion (not approved): store grain orientation and physical texture scale rel... | Decided |
| Q31 | Codex suggestion (not approved): explicit material mappings for Godot and Blender, with... | Decided |
| Q34 | Revisit retaining automatically created TechDraw drawing pages inside .FCStd (I68 delet... | Decided |
| Q36 | Three worker types? | Decided |
| Q37 | App name: Napkin / Napkin CAD, Model It, Modeln, SpeedCAD, Build It, Draw Print Build, ... | Decided |
| Q38 | William, the tenon cut (bundle 2026-12-20 121306): all 58 ops in that bundle replay wit... | Decided |
| Q39 | William, should a pull start as the last pull you made (Join or Separate, including an ... | Decided |
| Q40 | When you move a board that others are tied to (a stile with rails drawn on it), what sh... | Decided |

## Done work

Work list items that are finished (and Split ones whose parts are all done).

| # | Item | Status |
|---|---|---|
| T1 | Mirror fix: component instances mirror through a compound wrapper (FreeCAD 1.1.3 and 1.... | Done |
| T2 | Push/pull computes each boolean twice (a check, then FreeCAD's feature). | Done |
| T3 | Viewport freezes on every confirmed action: it reloads and re-analyses every board (463... | Done |
| T4 | Split the 2,700-line viewport script: tools as their own objects, one shared snapping/i... | Done |
| T5 | Flatten FreeCAD chains: back-to-back cuts on a board become one Cut with several cutter... | Done |
| T6 | Worker lifecycle: the app starts, watches and restarts the FreeCAD worker itself (today... | Done |
| T7 | Trackpad: orbit, pan and pinch-zoom without a middle/right mouse button. | Done |
| T8 | Native shell: a real .app with menus and file dialogs; Metal renderer. | Done |
| T10 | FreeCAD's command-line program keeps only 20 undo steps: the worker's MaxUndoSize = 500... | Done |
| T11 | Lines vanish (grid, axes, edges): 1-pixel GL lines get no anti-aliasing, and lines sit ... | Done |
| T12 | Linked board copies (A22c): Move-copies and arrays of boards become linked instances; w... | Done |
| T13 | Join by default (I04b): a rectangle drawn on a face and pushed out joins that board; B ... | Done |
| T15 | Materials (M03, Q3): wood card library (Wood Handbook numbers, CC0 face and end-grain t... | Done |
| T16 | Rejections take their dependents with them (Q7): one red wave, one message; independent... | Done |
| T19 | Quiet save indicator (Q22): 'saving…' / 'saved' in the status bar; the worker reports w... | Done |
| T20 | Assemblies you can enter (Q23): group boards; double-click to edit inside with the rest... | Done |
| T23 | Zoom too aggressive with a smooth-scrolling mouse (MX Master): zoom by the amount scrol... | Done |
| T24 | Mac-like interface: system font, a segmented tool control, native-looking buttons and s... | Done |
| T26 | Mirror groups (A11b): a mirrored copy and its original form a group you enter by double... | Done |
| T27 | Mirror across the plane of any face of an object (Q12), not just the red/green/blue pla... | Done |
| T28 | Hide and unhide boards (and assemblies), SketchUp style. | Done |
| T29 | Models opened in FreeCAD show everything hidden: Shop Sketch saved without FreeCAD's vi... | Done |
| T30 | Several windows: one FreeCAD worker serves every window, one window per model (W13); Ne... | Done |
| T31 | Redo (Codex S03): redo after undo; Escape cancels the current gesture before leaving an... | Done |
| T32 | Measurements (Codex S04): inches and feet, fractions (3/4", 1-1/2"), mm and decimals, s... | Done |
| T33 | Small distances: typed and snapped values bypass the 0.5 mm accidental-drag filter; mod... | Done |
| T34 | Selection (Codex S01): drag-box selection (window one way, crossing the other), Delete,... | Done |
| T39 | Document controller (A31): move the action list, sync, request tracking and save state ... | Done |
| T40 | Save generations and failure reporting (A32). | Done |
| T41 | Split geometry presentation and selection/context out of main.gd (A33). | Done |
| T42 | Split worker/replay.py (~1,800 lines) into modules: building boards (model.py), one fil... | Done |
| T43 | A short CLAUDE.md in each part's folder (worker/, viewport/, viewport/tools/): what tha... | Done |
| T44 | Write the window ↔ worker protocol down as one document (docs/protocol.md): every comma... | Done |
| T45 | Flaky quick-test step: 'the save indicator says Saving... | Done |
| T46 | Properties panel: select one piece, open Properties, and see and edit its FreeCAD value... | Done |
| T47 | Test runs collide on worker ports: two quick tests at once (Claude's and Codex's) both ... | Done |
| T48 | Scenario test: one worker session builds a busy fixture model (a carcass with panels, h... | Done |
| T49 | Run the tests more in parallel (the Mac has 8 cores; most test time uses one or two). | Done |
| T50 | Worker: replace the star imports (from common import *, from export import *: 19 of 27 ... | Done |
| T51 | Split viewport/tests.gd: quick-test sections and each recorded / targeted suite in thei... | Done |
| T52 | Restructure the decision log so agents read less: superseded rows in their own section,... | Done |
| T53 | Plane fits and face links (I40, I41, I42), ported from Codex's codex/plane-properties (... | Done |
| T54 | Plane fits: re-fit only boards whose source/target stock frame, label or settings chang... | Done |
| T55 | Remove duplicated/stale documentation while retaining the architecture map; leave every... | Done |
| T56 | Add a compact agent startup command: show checkout/worktree status, recent main commits... | Done |
| T57 | Lag at the start of a drag: Rectangle held at its start corner by its own snaps; Push/P... | Done |
| T58 | Copy an assembly into a row (3x, /3): each copy a linked assembly, editable spacing; en... | Done |
| T60 | Chains of face ties: a board tied to a board that is itself tied follows the whole chai... | Done |
| T61 | Face ties on linked copies: ties on a component's definition and its instances (from T14). | Done |
| T62 | Face ties on shapes other than plain rectangular boards (from T14). | Done |
| T63 | The colour cue for tied faces (from T14). | Done |
| T64 | Watch the model file and reload FreeCAD's saves automatically, with a wave (from T17). | Done |
| T66 | Lengths shown in the measurements box in your units, display rounding separate from sto... | Done |
| T67 | IDs that never collide across kept history branches (from T35). | Done |
| T68 | One undo step per user action (from T35). | Done |
| T70 | A late worker reply can't replace a newer state (from T35). | Done |
| T71 | History stage 2: keep abandoned futures in memory and show the history panel on the rig... | Done |
| T72 | History stage 3: keep branches across restarts, with checkpoints for old states (from T... | Done |
| T74 | Decision-log and handoff IDs given at merge: a branch writes placeholders (I-new-N, T-n... | Done |
| T75 | Move keyboard handling and the measurements box out of viewport/main.gd (2,100 lines) i... | Done |
| T76 | Split worker/test_scenario.py into a file per feature, found by name, so two branches a... | Done |
| T77 | Handoff entries that don't conflict: one file per entry (docs/handoff/), with the open ... | Done |
| T78 | Preserve drawing requests made while a sync is in flight; send drawing=true with the ne... | Done |
| T79 | A failed save is forgotten: save_pending logs the error and drops the pending save, and... | Done |
| T80 | The full test fails now and then, on main too: one recorded suite differs, a different ... | Done |
| T81 | Circle tool: centre then radius (typed or dragged), on the ground or a face; push/pull ... | Done |
| T82 | Line tool, closed outlines and split faces (I51): lines that close a loop make a face; ... | Done |
| T83 | Arcs: arc gestures (and rounded corners on outlines), exact in FreeCAD; arcs split face... | Done |
| T85 | Quick test: `[hide] View > Hidden geometry shows it ghosted` fails on every run tonight... | Done |
| T86 | A process outlives the quick test: capturing its output with $(...) sometimes never ret... | Done |
| T87 | Merge automation holes (a Codex review, 2026-11-22): integrate.py staged everything bef... | Done |
| T88 | Narrow main.gd's interface: tools reach into Main for shared state (move_tool.gd uses m. | Done |
| T89 | Integrator checks: a branch's protocol-version bump is renumbered at merge when main bu... | Done |
| T90 | A faster gate: tools/gate.sh runs the quick test then the full test (~3-4 min); merging... | Done |
| T91 | Merge bookkeeping by hand: integrate.py ends with "left for you: the Work list result a... | Done |
| T92 | Decision log rows are added by hand (five on 2026-11-22). | Done |
| T93 | What waits on William is kept by hand in the integrator's note (H050) and goes stale. | Done |
| T94 | Reshape the decision log as P23: the archive file, the subject index and headings, prin... | Done |
| T95 | Tests find themselves: every new test file today adds a line to tools/featuretest.sh an... | Done |
| T96 | The job queue (P24): tools/job.py take / beat / wait / done / watch / status, its state... | Done |
| T97 | Follow-ups land on the integrator's list (P26): 'Follow-up:' and 'For the integrator:' ... | Done |
| T98 | Worker sessions chain jobs (P27): job.py counts jobs per session name (take --session <... | Done |
| T100 | The map is the integrator's (P28): 'Architecture:' lines in a response (beside Follow-u... | Done |
| T101 | Recovery on opening follows A37: the newest file wins; finish a save of ours that stopp... | Done |
| T102 | Guard against running tests in the wrong checkout: quicktest.sh and gate.sh stop when t... | Done |
| T103 | Split integrate.py's main() into named steps (merge, settle conflicts, number IDs, arch... | Done |
| T104 | Make the worker's instructions cheap to read: BOARD.md's worker steps in plain words, r... | Done |
| T105 | job.py done accepts the last quick-test pass when every commit after it changes only th... | Done |
| T106 | The test scripts report progress and keep their output in the job: gate.sh, quicktest.s... | Done |
| T107 | A briefing for each job: job.py take prints, after the job's entry, only the rules that... | Done |
| T108 | Fillet tool: round a board's edges with FreeCAD's own fillet (exact, editable), once ed... | Done |
| T109 | Loops of lines and arcs: drawings that meet end to end and close (lines and arcs mixed,... | Done |
| T110 | Test helpers for failure paths: hold a worker reply back, drop and restore the worker l... | Done |
| T112 | Overlap by function (P45, job H115 for Codex): handoff.touches() reads backticked names... | Done |
| T113 | Thin main.gd (~2,130 lines → ~800), behaviour unchanged, one section per job, as filler... | Done |
| T114 | A worker's question doesn't need William's keyboard: scope questions (a file or functio... | Done |
| T115 | Briefs the tools can read: a check when a job is marked Ready that its Touches are full... | Done |
| T116 | Tooling follow-ups: feature-test logs named by folder, so same-named worker and viewpor... | Done |
| T117 | Wire passive job-usage lifecycle hooks (take, done, return, merge) into tools/job.py an... | Done |
| T119 | Role-aware startup report (--role integrator / worker): --role integrator surfaces open... | Done |
| T120 | Briefing-officer startup and read-only queue reads: surface interrupted merges (shopske... | Done |
| T121 | One-step handoff archival (--commit and --push on tools/handoff.py archive with sandbox... | Done |
| T122 | Rectangle after-the-fact typed dimensions: numbers typed right after creating a rectang... | Done |
| T123 | Move array live preview: typing xN / Nx / *N / /N during a Move previews the array befo... | Done |
| T124 | Auto-set document units from first typed length with an explicit unit when the document... | Done |
| T125 | Fix Pull and autosave lag: stop latching TechDraw generation onto every autosave (1.7 s... | Done |
| T126 | Token benchmarker (tools/usage.py): vendor job-usage into tools/, fix AGY transcript pa... | Done |
| T127 | Enter and edit components, and upgrade Codex's Properties window (viewport/property_pan... | Done |
| T128 | Make tools/job.py take robust against parallel Gemini worker session collisions: detect... | Done |
| T129 | Improve tools/usage.py holes diagnostics: strip AGY quoted targets, flag only overlappi... | Done |
| T130 | Auto-unblock queued jobs immediately when their dependency job(s) merge and push. | Done |
| T131 | Quiet-by-default `tools/test_*.py` suites: print only `FAIL` lines and summary by defau... | Done |
| T132 | Integrator startup friction: (1) startup.py brief prints a ready-to-run 'integrator.py ... | Done |
| T134 | One start script per agent role that loads its onboarding context (identity, principles... | Done |
| T136 | Self-generated architecture map: current and proposed, unbuilt work ghosted, job-board ... | Done |
| T138 | Compress ARCHITECTURE.md heavily so the start-up brief can carry the map (about 80 KB t... | Done |
| T139 | Rename the app to Napkin: what you see, the built app, folders, and the code and docs t... | Done |
| T140 | Decide when and how William's new organization principles take effect, and how they sit... | Done |
| T141 | William tries the Polygon tool by eye in a rebuilt app (tools/BUILD_THE_APP.sh). | Done |
| T142 | A Work list item is marked Done automatically when the job (or last of its jobs) that c... | Done |
| T143 | Move tools/usage.py (2,760 lines, token benchmarking) and its tests out of the project'... | Done |
| T144 | Two tool follow-ups: a too-big corner fillet radius says why (H086's follow-up); Polygo... | Done |
| T145 | Go through the ultra review findings (William's /code-review ultra of Gemini's stretch,... | Done |
| T146 | Atomize the principles and past decisions: one file per ruling (G, P and the rest), wri... | Done |
| T147 | Plane fits keep their target and stay correct when boards are cut, flipped, chained or ... | Done |
| T148 | The worker turns off FreeCAD's backup files (CreateBackupFiles) in the shared user pref... | Done |
| T149 | Tools and habits take the organization's names (FOR_<doing>.py; WHEN_<this>_<DO_THAT>.p... | Done |
| T150 | Personal spaces take the rest of the proposal: a journal about how the work felt (not w... | Done |
| T151 | Tests run by what changed: a branch that touches only tools, guides, the log or persona... | Done |
| T154 | Faster tests: cut the waits (the gate's ~100 s, the quick test's viewport lanes, FreeCA... | Done |
| T155 | Find a home for (or delete) the loose files at Napkin's top level: 'Codex's suggestions... | Done |
| T156 | One personal space per model and job (sonnet-coder, opus-coder, gemini-hydrogen-coder, ... | Done |
| T157 | Replay's reply says cmd sync (protocol finding 6): a consumer matching a reply's cmd to... | Done |
| T158 | The window sends the op list's name nested (oplog.name) but the worker's run_sync reads... | Done |
| T159 | Clarify push_pull and separate its jobs: one op today extrudes a profile or face, cuts,... | Done |
| T160 | Check every field the window sends in an op is one the worker reads (today unknown fiel... | Done |
| T161 | Think through plane-fit face numbering: faces are 0-5 (Left..Top) on plain stock but 't... | Done |
| T162 | Fits become their own ops: plane_fit and replace_fit leave property_edit as fit and unf... | Done |
| T163 | Suspected bug (found by H179's T161 proposal): flipping a board (mirror with replace) t... | Done |
| T164 | Find a home for (or delete) Napkin's three top-level reference docs: 'Codex's suggestio... | Done |
| T166 | Integrator's doubts about H205, for William to look at once it has run for a few days: ... | Done |
| T169 | Build I82 (components and arrays the SketchUp way): check each part against the app, fi... | Done |
| T170 | Bring William's hopper workshop (an animated, width-aware hopper picture made with Chat... | Done |
| T171 | Mutation testing: plant small bugs (flip a comparison, delete a line, change a constant... | Done |
| T172 | Dense tests: a few front-line tests that fail for whatever would fail many others (a lo... | Done |
| T173 | Reduce the merge gate: drop probes from the gate only where the kill matrix shows a den... | Done |
| T174 | One quota reader: a 'quota left now' function in comitatus/09_Tools/MEASURE_TOKEN_USE.p... | Done |
| T175 | Measure what agents read per job, from their saved transcripts (ChatGPT's review, 2026-... | Done |
| T176 | Go through the start-up briefs (02_Habits/REMEMBER_WHO_YOU_ARE.py: the integrator's, th... | Done |
| T181 | Seeing what you've selected: editable main values of the 2D shapes and pulls (also with... | Done |
| T182 | Blue means too many things: selection, a new rectangle, and the original in an array | Done |
| T183 | Sensible offsets: placement shows where the base sketch is from the origin, instead of ... | Done |
| T184 | The document is the only thing that adds to the op list: one doc.add_op() that makes th... | Done |
| T185 | Op contracts check what's inside a Plane, FaceRef (body, normal, point), Direction and ... | Done |
| T186 | The hopper records each job's numbers at merge (files and parts touched, lines, attempt... | Done |
| T187 | The hopper doesn't start a second integrator while the lock holder is active: no launch... | Done |
| T188 | Quick test runs the dense set: the scenario models split into lanes, the level-1 test f... | Done |
| T189 | Dense test: the same model moved, turned and mirrored gives the same answers (transform... | Done |
| T190 | Dense test: every step of every scenario model keeps the invariants (valid solids, mate... | Done |
| T191 | Dense test: a bookcase built step by step, then its cut list, drawing page and glb expo... | Done |
| T192 | Contracts for the five op types that have none (move, mirror, push_pull, fit, property_... | Done |
| T193 | mutate.py scores a candidate test against the mutants a group of tests caught (--target... | Done |
| T194 | Composite test for the worker link and saving group (serve, model_units, outside_save, ... | Done |
| T195 | Composite test for the editing group (combos, arrays, branch_ids, generations, cut_ties... | Done |
| T196 | Composite test for the fits and files group (plane_fit, native, floor_copy, drawing_mov... | Done |
| T197 | A duplication scan of the app: a script lists near-identical code across worker/ and vi... | Done |
| T198 | A what-would-we-build-today review of the six most-changed app files: ranked findings, ... | Done |
| T199 | File > Drawing works again, end to end: drawing.py reads the model's journal, views.jso... | Done |
| T200 | serve.py's ownership rules get named checks: one per rule the mutation run shows untest... | Done |
| T201 | Old-layout models go through the updater: a .napkin.json beside a model is refused at o... | Done |
| T202 | main.gd: the 22 test-mode flags become one suite name, set in one argument loop; tests.... | Done |
| T203 | The model file keeps one op list: Napkin stops writing NapkinOps and reads the journal ... | Done |
| T204 | Probe: what would a snapshot per op (or a keyframe every N ops) cost, measured in FreeC... | Done |
| T205 | Undo past 20 steps rebuilds from the newest autosave, not from empty (5.4 s -> ~0.5 s o... | Done |
| T206 | Facts both sides need live in one shared file both read: unit formats and roundings, un... | Done |
| T207 | The sync reply carries the boards (bodies.json's contents); mesh files stay files; one ... | Done |
| T208 | Integrator: write a job for a contribution to FreeCAD itself: let a headless FreeCAD (f... | Done |
| T209 | Architecture review by a second family: how we'd build Napkin today from its principles... | Done |
| T210 | Codex argues with the architecture review: a second family checks H258's diagnosis and ... | Done |
| T211 | Probe: can the window apply FreeCAD's answer halfway (a sync sent while rejected action... | Done |
| T212 | Probe: does the window stutter while it takes in a large answer? | Done |
| T213 | Probe: where a sync's ~480 ms goes on a 200-board model (FreeCAD recompute, each op's h... | Done |
| T214 | Probe: what slows our jobs down, from the records: returns, conflicts, files that queue... | Done |
| T215 | A board no longer vanishes after an undo or a rejected Move before FreeCAD answers: one... | Done |
| T216 | Sync on a big model ~8x faster: stock frames cached with the board entry, the array ind... | Done |
| T217 | No stall on the first action or after a reload: warm the draft and wave shaders at star... | Done |
| T218 | Workflow friction (H263): agent-handoff.md's generated lists stop being committed; the ... | Done |
| T219 | The hopper routes by job size (P89): For: large / medium / small in briefs; hopper_sett... | Done |
| T220 | ARCHITECTURE.md in levels: decide with William whether the map is useful and how to mak... | Done |
| T221 | Briefs list their files from the tools: one command builds a brief's Touches from the f... | Done |
| T222 | Worker feedback becomes a hopper job (P93): at 10 unread entries the hopper queues a di... | Done |
| T223 | Retire the eight worker tests whose every caught mutant another test also catches (12-0... | Done |
| T224 | Fold the unique checks of test_serve, test_outside_save and test_length_protocol into t... | Done |
| T225 | The day gate follows P98: the dense set plus the tests covering changed files, not the ... | Done |
| T226 | Shared facts live only in memory: the worker holds them as Python and sends them in hel... | Done |
| T227 | Log mismatches between what the viewport predicted and what FreeCAD answered, during or... | Done |
| T228 | Self-checking saves: after an idle save, when the person has paused and the CPU is free... | Done |
| T229 | Message checks: each side checks every message it sends and receives against the protoc... | Done |
| T230 | Tests for saving and reopening that the mutation run found unchecked: Session.save, Ses... | Done |
| T231 | A48: a face pull's start is relative to the face it came from (corner nearest the compo... | Done |
| T232 | Result contracts where mutation testing found unchecked behaviour (G18, agreed by Willi... | Done |
| T233 | A50: a piece pulled off a linked board's face reaches every copy of that board (H286 le... | Done |
| T234 | Undo past a FreeCAD file adopted with no Napkin journal keeps FreeCAD's geometry (H283:... | Done |
| T235 | The Properties panel fits its width for a board in an assembly (H286: the position's ex... | Done |
| T236 | A joined pull's draft (⌥) keeps the board's sides and outline until FreeCAD answers (H286) | Done |
| T237 | An array's Number is editable in the Properties panel: an op adds or removes a row's co... | Done |
| T238 | Ungroup / leave assembly: a board can be taken out of an assembly, re-based at its corn... | Done |
| T239 | Load-aware tests: every test wait scales with the machine's load, so a busy machine doe... | Done |
| T240 | A51: mirror, flip and move of a board with a pulled piece take the piece too (mirrortes... | Done |
| T241 | The window reads which ids an op makes and refers to from the worker's op contracts (se... | Done |
| T242 | Corner arcs tug harder and repeat (I88): ARC_TANGENT_PX reach for the tangent end and b... | Done |
| T243 | Research: how FreeCAD could hold Napkin's guide lines (I90): a few sketches, one per pl... | Done |
| T244 | Guide tool (I90, I91): T makes grey dashed guides as SketchUp's Tape Measure does (drag... | Done |
| T245 | Guides pulled off an axis or a drawn line make parallel guide lines (William's 'morror ... | Done |
| T246 | Axis extension lines: the axes run on past the origin as dotted lines in their colours,... | Done |
| T247 | Models open in view in FreeCAD: the saved camera fits the model, so Fit All isn't needed | Done |
| T248 | Operations stack on an array from outside and on its component from inside (A52) | Done |
| T249 | Select edges and faces inside a board: click, click again to grow, Cmd-click adds (I93) | Done |
| T250 | Solid tools: Union, Subtract, Intersect, Trim (I95) | Done |
| T251 | Toolbar icons: an original icon set as a mock-up for William, then in the app (U05) | Done |
| T254 | Native structure trial: rebuild 'morror array holes' through Napkin's worker two ways (... | Done |
| T255 | PartDesign structure (A54): boards as Bodies (step 1), native rows (step 2), then H308 ... | Done |
| T256 | Integrator's feedback of 2026-12-06 (William: 'fix them yourself or spin up jobs'): rea... | Done |
| T257 | H322's feedback digest: the save self-check mismatch on William's drawing (Extrude001's... | Done |
| T258 | Fillet draft at corners: where two or three rounded edges meet, each edge's end caps st... | Done |
| T259 | Row copies report the whole row's volume: the recorded Move suite's three /3 copies rea... | Done |
| T260 | A filleted board's world_bbox is ~7.4 mm too big: OCCT's untessellated BoundBox bloats ... | Done |
| T261 | A resumed Claude worker can sit idle: H327's resumed session (after the 2026-12-06 shut... | Done |
| T262 | Tell a running worker something: ANSWER_A_WORKERS_QUESTION.py refuses unless the worker... | Done |
| T263 | A merge conflict leaves main mid-merge and MERGE_JOB.py --continue can't resume it: set... | Done |
| T264 | Retire the old board layout: convert the last four old-layout files, then remove the Ap... | Done |
| T265 | Split worker/move.py: the row machinery (LinearPattern and Draft rows, spacing, nudges,... | Done |
| T266 | One protocol version: the window takes it from the worker's hello (keeping a minimum it... | Done |
| T267 | One board-kind layer in the worker: every module asks one adapter for a board's shape, ... | Done |
| T268 | Keep the reading cost data current: tests/reading_cost.json was last refreshed 2026-11-... | Done |
| T269 | Picking: Godot's ray against a board's trimesh collider can return the bottom face thro... | Done |
| T270 | Old-file updater safety: update_old_files.py DEFAULT_PATHS includes William's 04_Napkin... | Done |
| T271 | Saving edge case: after a crash during an outside-save wait, Keep Napkin's on the new w... | Done |
| T272 | A fit's stored target point (SSTargetPoint) is set only when the fit is made, not after... | Done |
| T273 | Plane orientation through turns and reflections: define how a normal-only plane carries... | Done |
| T274 | Shop drawings end to end: verify the drawing command on a fresh model (it still passes ... | Done |
| T275 | Geometry checks on sloped and oblique faces: check Circle's radius on a sloped face; a ... | Done |
| T276 | Performance leftovers: rebuild past 20 undo steps from the newest autosave (5.4 s to ~0... | Done |
| T277 | Test hygiene: the second-click quick checks ([rect], [circle]) flake under load (five s... | Done |
| T278 | Mutation catch rates: low in worker/drawing.py (14.5%), worker/materials.py (25%), work... | Done |
| T279 | Workflow tool nits (G15: no tests, use finds bugs): Codex session counting needs CODEX_... | Done |
| T280 | Arrays in the window: a Number edit draws no draft until FreeCAD answers (G01); Number ... | Done |
| T281 | Properties panel extras: show the main shape's position on its board read-only; a loose... | Done |
| T282 | Exact selection of native curved edges and faces: curved boundaries select by tessellat... | Done |
| T283 | Axis snap follows the drawn axes: inference.gd AXIS_LENGTH (2000 mm, positive only) vs ... | Done |
| T285 | Three small feel choices from finished jobs: (1) should a dependent board's wave turn r... | Done |
| T286 | Coupling findings without integrator overhead: job_metrics writes them to a generated t... | Done |
| T287 | quicktest.sh --section=<name>: run the lane holding that quick section (and print which... | Done |
| T288 | test_inventory.py --coverage: a faster path or a timeout (it ran past 10 min in H337, s... | Done |
| T289 | FreeCAD undo PR, every test before posting: a GUI build with the H349 patch (the Number... | Done |
| T290 | Tool variants in the toolbar: a small down arrow beside each toolbar button that has mo... | Done |
| T291 | Solid tools on the toolbar: a Solid button with H354's down arrow (Union, Subtract, Int... | Done |
| T292 | Chamfer as a variant of the Fillet tool: PartDesign::Chamfer (equal distance, two dista... | Done |
| T293 | Edge profiles: router-style profile cut and inside-corner profile add (PartDesign sweep... | Done |
| T294 | Push or pull a profile to a point: a taper to an apex (pyramid, cone, spire), FreeCAD n... | Done |
| T295 | Connect two 2D drawings with a curve: a solid between two drawn profiles following a dr... | Done |
| T296 | Draw 2D shapes on slanted planes, not only on existing faces or the ground: a tilted dr... | Done |
| T297 | A Rotate tool: turn boards and drawings about an axis with a protractor, SketchUp style... | Done |
| T298 | Build edge profiles (I98, H357's approved design): worker ops and presets, Fillet tool ... | Done |
| T299 | Curve: a variant under the Line tool drawing FreeCAD Sketcher's own cubic B-spline by c... | Done |
| T301 | Grouping on the toolbar: a button (or buttons) to make an assembly group and a componen... | Done |
| T302 | Feedback box: one click saves William's note with a screenshot, his last keys and mouse... | Done |
| T305 | Worker tooling from the H359 digest: dense plan for new worker modules, quick-test --se... | Done |
| T306 | Move's draft honours a live fit: a board moved along its fit axis stretches with its fi... | Done |
| T307 | Middle snapping: face centres in the snap engine (I104) | Done |
| T308 | Guide copies: 5x and /5 after a guide offset (I105) | Done |
| T309 | Fix the four window-test failures from today's merges (first windowed run, 2026-12-08 e... | Done |
| T310 | Scale snap marker by camera distance so it stays a constant screen size when zoomed in ... | Done |
| T311 | Countersunk screw holes (William, feedback 2026-12-08 211935: 'one more feature in orde... | Done |
| T312 | Board history scrubbing in Properties: allow stepping through a board's FreeCAD feature... | Done |
| T313 | Guide tool parallel guide near fillets: dragging from a filleted corner on b1 starts a ... | Done |
| T314 | Guide tool arrow-key axis locks: respond to Right/Left/Up axis locks just like Move too... | Done |
| T315 | Push/Pull on thin filleted face: William couldn't push b1's left face in wall mount.FCS... | Done |
| T316 | Multi-scale fractal-like zoom lines: explore zooming in/out where fine line clusters me... | Done |
| T317 | Click blank space to leave a group: in Select tool, clicking empty space outside the gr... | Done |
| T318 | Viewport lag feeling on wall mount.FCStd: investigate hover/pick/snap frame cost on fil... | Done |
| T319 | Distance box keeps last move distance highlighted in blue: after a Move, show the last ... | Done |
| T320 | Leftover region line after pull and faint fillet edge highlight: drawn line r16 from th... | Done |
| T321 | Edit a fillet's radius afterwards (and per corner): let William widen or adjust a fille... | Done |
| T322 | Push/pull on a filleted edge / keeping fillets last in FreeCAD's order: decide how push... | Done |
| T323 | Per-object undo tree with merging (William, 2026-12-09, from T312): each object keeps i... | Done |
| T324 | Read the coders' journals for what each enjoys and how they work, and let the hopper le... | Done |
| T325 | Fast thread preview and performant thread modelling for screw holes (William, 2026-12-0... | Done |
| T326 | Axis lines break up close in: with the origin behind the camera, the +Y axis draws as a... | Done |
| T327 | Dashed negative axes: dashes of a definite size and place along the axis (not screen-me... | Done |
| T328 | Grid snap in an imperial model snaps to imperial steps, not 10 mm (William 2026-12-10 2... | Done |
| T329 | Follow through on the architecture review of 2026-12-11 (docs/proposals/architecture-re... | Done |
| T330 | Move the organization's tools (job queue, hopper, integrator, handoffs, decision log, t... | Done |
| T333 | After the window cleanup: what next, from H477's measure (docs/proposals/phase-3-measur... | Done |
| T334 | Pull end taken from another object's face should stay linked to it (William, feedback 2... | Done |
| T335 | Push/Pull default: woodworking pulls are mostly a separate piece, not Join (William 202... | Done |
| T336 | Screw (hole tool) on curved faces: William asked 'do screws not work on curved surfaces... | Done |
| T337 | Screw wave and failure: amber wave should run down the screw's shaft from the head, sho... | Done |
| T338 | Two separate things (William 2026-12-11 feedback 174016 and 173410; corrected by Willia... | Done |
| T339 | Model history: genie-out-of-the-bottle effect on open and a small ghost picture per ste... | Done |
| T343 | Polar rows: Delete and Make Unique (found by H494 and H495; wrong before and after both). | Done |
| T345 | Linked values the way a spreadsheet links cells (William's model: Apple Numbers): in a ... | Done |
| T346 | Four bugs from William's feedback, 2026-12-11 22:54-23:02, all in ~/Documents/Napkin/Un... | Done |
| T347 | A group's Properties (William 225834: 'it would be nice to have the clickable history l... | Done |
| T348 | Model history rail against the GPT undo-tree mock-up (William 230324: 'I feel like this... | Done |
| T349 | Mirror suite: press Escape twice after a typed value (T319 made one Escape clear the ke... | Done |
| T350 | Snap: the straight-edge fallback H397 added to inference.gd snap() runs for any picked ... | Done |
| T351 | Row names in Properties read alike for every kind: today a linear row is 'Array of 4 Re... | Done |
| T352 | Slicer list as a preference: add 'slicers' to preferences.gd DEFAULTS and validation, r... | Done |
| T353 | Render: the status line says the first render on a Mac can take a few minutes (Blender ... | Done |
| T354 | Leaving a model: the status line says 'saving X before closing…' while a switch to anot... | Done |
| T355 | PolarPattern detach: the detached board links to a live single-board definition (today ... | Done |
| T356 | From the H518 digest: (1) night tests build the app (tools/BUILD_THE_APP.sh in fulltest... | Done |
| T358 | Token-burn probe (William, 2026-12-13: 'find a reliable proxy for token burn on the dif... | Done |
| T359 | Re-attribute H542's corrections by reading each one (William, 2026-12-13: 'What I care ... | Done |
| T360 | Trace the true origin of H550's 28 inherited/nearby faults (William, 2026-12-13: 'did a... | Done |
| T361 | Design changes caused by unthought-through work (William, 2026-12-13: 'me changing the ... | Done |
| T362 | Quota-percent burn per job (William, 2026-12-13: 'Is it possible to get % burns in for ... | Done |
| T363 | Token records count right (H549 found): reading_cost.py overcounts Codex about 50x by m... | Done |
| T364 | Route by Touches (P109): the hopper scores each brief from its Touches line with H542's... | Done |
| T365 | Record who did each job at merge: coder model and thinking, the integrators who briefed... | Done |
| T366 | Every bug or fix job traces its bug's origin: the hopper adds the request to the brief,... | Done |
| T367 | Random routing: the hopper sends a share of jobs (10%) to a random agent among those it... | Done |
| T368 | Cost per lasting job: per model, the quota a job used plus the quota of the later jobs ... | Done |
| T369 | William's time on bugs counts in a job's cost: estimate the minutes he spent finding an... | Done |
| T370 | The every-10-merges metrics review reports per model: weekly quota per job against the ... | Done |
| T371 | your call: draw how you picture the Model history panel; H569 waits for it. | Done |
| T372 | When a coder takes a job whose worktree already holds uncommitted changes (an interrupt... | Done |
| T373 | Give Astra its own integrator space and select the right personal space from the model ... | Done |
| T374 | Give the integrator a compact startup, three optional priorities and a shared handover ... | Done |
| T377 | Keep toolbar icons and hit targets stationary when selection and tool state change | Done |
| T378 | Temporarily fade occluding objects during Push/Pull to expose usable snap targets | Done |
| T379 | Build the Moravian workbench in Napkin for a later comparison with the original native ... | Done |
| T380 | Let the document own rejection and removal of dependent actions | Done |
| T381 | Remove tool-to-tool imports and share array count parsing | Done |
| T382 | Share the radius gesture between Circle and Polygon | Done |
| T383 | Submit tool operations without manual sync calls | Done |
| T384 | Separate FreeCAD request scheduling from document state | Done |
| T385 | Deliver Hopper wake-ups to the current integrator and expose missed delivery | Done |
| T386 | Investigate worker Terminal windows left open after job and pair transitions | Done |
| T387 | Show recent Hopper and integrator actions at startup with more history on demand | Done |
| T388 | Arc tool plane and axis locks (William's bundles ~/Documents/Napkin/Feedback/2026-12-17... | Done |
| T389 | Draft leftovers on curved boards (William's bundles ~/Documents/Napkin/Feedback/2026-12... | Done |
| T390 | Pull-to-face links in Properties (William's bundles ~/Documents/Napkin/Feedback/2026-12... | Done |
| T391 | Tape during a pull (William's bundle ~/Documents/Napkin/Feedback/2026-12-17 223237: 'di... | Done |
| T392 | Screws snap to a grid on curved faces (William's bundle ~/Documents/Napkin/Feedback/202... | Done |
| T393 | Gentler grid snap and a way to turn it off for a moment (William's bundle ~/Documents/N... | Done |
| T394 | Fillet radius hint and default (William's bundle ~/Documents/Napkin/Feedback/2026-12-17... | Done |
| T395 | Edge lines thin with distance (William's bundle ~/Documents/Napkin/Feedback/2026-12-17 ... | Done |
| T397 | Linked fields with several references and real maths, the Apple Numbers way (William, 2... | Done |
| T398 | Line's chord takes the arrow-key axis/plane locks like the 2-point arc now does (H617 f... | Done |
| T399 | Linked fields, the window half: rounded coloured tokens per reference, the model lights... | Done |
| T400 | Build the curved-face grid (T392 proposal, H624): worker face_grid frame, Inference.on_... | Done |
| T401 | your call: on a curved face, does the screw grid count from the board's edge (built tha... | Done |
| T402 | Push/Pull: a plain number typed right after a finished pull retypes its distance, as Sk... | Done |
| T403 | Linked fields: a face link as a token (pick a face into an armed cell, the face lights ... | Done |
| T404 | Bug: a blind hole into a curved face (60 mm fillet, depth 10 at 40°) removes nothing wh... | Done |
| T405 | A blind hole on a fillet/chamfer face follows the surface when that dress-up's radius o... | Done |
| T406 | Coder stats count unfinished work and small quota: a job whose leftovers needed more jo... | Done |
| T407 | Coder stats: record the Duet (Claude on the web) PRs #1-15 as their own coder 'duet': r... | Done |
| T409 | Probe: take a part file edited in FreeCAD back into Napkin Assembly (A69): what edits c... | Done |
| T412 | your call: two choices from the H637 probe. | Done |
| T413 | Plain Napkin: when FreeCAD saves the model, turn what it can into Napkin actions on the... | Done |
| T414 | Bug: Move's prediction is wrong for a board that follows the moved one (b3 off by 304.8... | Done |
| T415 | Check: do Push/Pull and profile cuts on a fillet's or chamfer's own face share H629's f... | Done |
| T416 | Test helpers the coders asked for (H635 digest): click through the Guide tape (two clic... | Done |
| T417 | Napkin's unsaved actions go to a history branch when FreeCAD saves the same file (A72),... | Done |
| T420 | A job can change comitatus: a companion comitatus worktree and branch, merged with the ... | Done |
| T421 | Finish separating comitatus from Napkin: org records (board, briefs, job stats, feedbac... | Done |
| T422 | The merge tool numbers the protocol version, and the version history is generated, not ... | Done |
| T423 | Learn when each coder's quota really comes back: OpenAI's and Google's listed reset tim... | Done |
| T424 | Fewer commits: squash-merge each job (one commit on main with its records), keep high-f... | Done |
| T425 | Finish the migration: apply the records move (BOARD, briefs, job stats, feedback, follo... | Done |
| T426 | Straggler sweep after the migration: find org files, stale tool paths and leftovers sti... | Done |
| T427 | Merge tool follow-ups from H648: (1) a response that says 'Completes: none' (partial jo... | Done |
| T428 | Move the org-only Work items and the org proposals to comitatus (H650's last two items,... | Done |
| T429 | Coder work patterns and a live dashboard: who completes jobs when (bursts and breaks pe... | Done |
| T430 | New file doesn't open: William tried twice (bundle 2026-12-19 200626) | Done |
| T431 | Typed numbers after a pull: the typed length ignores the pulled direction, and typing s... | Done |
| T432 | Snapping and pointer feel: over-eager snap capture, jumpy movement, scroll caught under... | Done |
| T433 | Selection and context bugs: something deleted by itself, right-click Hide doesn't hide,... | Done |
| T434 | Rectangles on faces: arrow keys pick the sketch plane as they do for lines, and drawing... | Done |
| T435 | Components and instances, as William met them: why the top rail follows the style, why ... | Done |
| T436 | Model history names what each step made: 'made rectangle', 'pulled prism', 'made array'... | Done |
| T437 | Tenons: mirroring a tenon across the middle of another board didn't work, and William c... | Done |
| T438 | Guide looks: a proposal with five different looks for guidelines, keeping that they fee... | Done |
| T439 | Cut the tests outside the app down to what P113 protects: sort every check in comitatus... | Done |
| T440 | Merge tool, two-repo robustness (integrator, 2026-12-19): (1) when the code base's merg... | Done |
| T441 | One FaceRef/PlaneRef builder at the viewport-worker boundary (H663 group 1, sure): ever... | Done |
| T442 | One board feature-stack API in the worker (H663 group 2, sure): plane_fit, fillet, hole... | Done |
| T443 | One screen-space snap pipeline (H663 group 3, sure): inference.gd defines snappable ref... | Done |
| T444 | One draft dependency solver for followers and fitted ends (H663 group 4, partial guess)... | Done |
| T446 | A separate piece pulled inside an array or off a linked copy lands on every copy (A73):... | Done |
| T447 | Feedback bundles show what the hands did: modifiers held and toggles on every pull, Pus... | Done |
| T448 | Push/Pull end conditions by the mouse and Tab (I-ruling of 2026-12-20): Option only Joi... | Done |
| T449 | Array edits, the rest after H665: a separate piece on loose linked copies and turned ro... | Done |
| T450 | worker/arc.py projects only the origin onto the exact face; mid and end aren't projecte... | Done |
| T451 | Comitatus jobs: comitatus's tests run from a job's companion worktree (a scratch two-re... | Done |
| T452 | Test tools: a quick-test lane stopped at 480 s takes its Godot, worker and lanes.py wit... | Done |
| T453 | Feedback triage: READ_WILLIAMS_FEEDBACK says how far the app build is behind main and w... | Done |
| T454 | Modes you can see (I-ruling of 2026-12-20 on modifier keys): every Option/Shift mode to... | Done |
| T455 | Move: M again cycles Move, Copy, Mirror, Mirror copy (I120); Shift no longer toggles Mi... | Done |
| T456 | Every pixel preference in points (William, 2026-12-20: 'make them all points ... | Done |
| T457 | worker/curve.py (op_curve) checks control points against TOL before a redundant resolve... | Done |
| T458 | Feedback bundles record the active tool's lock (axis or inference lock) in state.json, ... | Done |
| T459 | The hopper picture says why each job sits where it is (William, 2026-12-20: the watcher... | Done |
| T460 | Trim can't cut a board that is a mirror's source: 'Target plane is parallel to this dim... | Done |
| T461 | A Napkin Assembly launcher like Napkin.app: click it and it builds from main when main ... | Done |
| T462 | Drawing set per D05: an assembly sheet with overall dimensions, then a dimensioned draw... | Done |
| T463 | A user's trial: Codex builds a 5-panel door with through tenons and chamfered panel edg... | Done |
| T464 | Push/Pull starts as the last pull made, Join or Separate (I123); after H672, which rewo... | Done |
| T465 | Properties edits report 'Property changed; refresh before editing it' after the value a... | Done |
| T466 | Trim and Subtract show which board is the cutter before you confirm (box selection has ... | Done |
| T467 | Rectangle on a face: typed signed lengths that go off the face, and a start near anothe... | Done |
| T468 | Move/Copy: lock to a world axis and type an exact displacement; an array's spacing edit... | Done |
| T469 | Make Unique on a copy's right-click menu; say plainly when a click picks the whole row ... | Done |
| T470 | Live fit while drawing: a rail or panel snapped between two stiles keeps fitting them w... | Done |
| T471 | Push/Pull's tip over a linked row member says what the pull will do (I124): from outsid... | Done |
| T472 | The hopper's feedback digest takes an H number already used by a brief committed on com... | Done |
| T473 | The tools do the integrating, not the integrator (William, 2026-12-20): one command mer... | Done |
| T475 | Trim with a row as the cutter does one Boolean over all members, not one cut per member... | Done |
| T476 | A batch merges jobs that change comitatus too, and Work-item status files never stop a ... | Done |
| T477 | A Preferences window in the app (William, 2026-12-20: 'the preferences window in the ap... | Done |
| T478 | Trim with a row as cutter fails outright when one member overlaps no target ('Board 41 ... | Done |
| T479 | Trim with several tenons as cutters into a stile that already has dados refuses 'would ... | Done |
| T480 | Make Unique on a panel that was a Trim cutter undid its groove in the stile once, but n... | Done |
| T481 | The status line keeps showing an old refusal during later successful actions, so a fres... | Done |
| T482 | Two merge snags on 2026-12-20 the tools should settle themselves: (1) MERGE_THE_BATCH l... | Done |
| T483 | The hopper picture run from comitatus shows an empty queue: render_root takes the folde... | Done |
| T484 | Investigation tools from the H703 digest: replay_bundle.py prints volumes and each refu... | Done |
| T485 | Test helpers from the H703 digest: quick harness enters a nested level (row > station >... | Done |
| T486 | Engine fixes from the H703 digest: digest_brief says Work items live in the code base's... | Done |
| T487 | Ties in use, from William's door (2026-12-20 20:17-20:24): a tied board's Properties va... | Done |
| T488 | Snapping on William's door (2026-12-20): 'should snap at intersection of grid and tape ... | Done |
| T489 | William's door (2026-12-20): a property edit of a sketch constraint (Sketch002 Constrai... | Done |
| T491 | When a batch's gate fails, MERGE_THE_BATCH should find the job that broke it (run the f... | Done |
| T492 | A job taken while a batch sits merged but not yet gated on main branches from that batc... | Done |
| T493 | your call: in Trim's preview (box selection, H694), what should clicking a board do? | Done |
| T494 | A tie that can't hold refuses the user's whole action instead of letting go (I77): Will... | Done |
| T495 | Typed mixed fractions with a space don't parse: '56 5/16', '56 5/16"', '56 5/16 in' all... | Done |
| T496 | Booleans are slow on William's door: 'freecad is still working on the bools; we might n... | Done |
| T497 | Stopped chamfers and fillets: 'need a way to stop chamfer/fillet at intesection point' ... | Done |
| T498 | William's door must keep building: a scripted replay of his own actions from his model'... | Done |
| T499 | your call: should '56-5/16' read as 56 5/16 (a woodworker's hyphen)? | Done |
| T500 | A companion branch whose only comitatus conflicts are in generated records (05_Jobs/<co... | Done |
| T501 | Generated-record conflicts merge themselves: when a job's comitatus companion conflicts... | Done |
| T502 | Stopped chamfers and fillets at a corner: two edges of one board meeting at a corner, e... | Done |
| T503 | your call: Chamfer and Fillet: a plain click goes through (follows tangent curves and t... | Done |
| T504 | Trim panel: Cutter and Loses material lists with grab handles and a Cut button (I128); ... | Done |
| T505 | Chamfer and Fillet through and stopped modes with Option-click (I130). | Done |
| T506 | Every highlight and cue colour in the 3D view in Preferences, editable live, so William... | Done |
| T507 | Stopped chamfers and fillets on two boards meeting at a frame corner (a stile and a rai... | Done |
| T508 | Challenge H729 (frame-corner mitres): an independent agent tries to break it before it ... | Done |
| T509 | Follow-up bugs, batch 1: Move's drag on a sloped plane rounds in world axes (H350); a P... | Done |
| T510 | Guide copies are one undo step (I132): the first grouped step in history, toward T68 | Done |
| T511 | The history panel reopens each model as you left it (U-new): opened branches, size, doc... | Done |
| T512 | Older quick sections and recorded suites test on the real grid step, not a pinned 10 mm... | Done |
| T513 | your call: at the camera's 50 m limit the dashed far axis still shows faint 10 cm gaps ... | Done |
| T514 | The History step button's wave front follows the button's rounded corners (a shader or ... | Done |
| T515 | Sweep's gap bridge becomes native FreeCAD (no Part::FeaturePython SweepPath), so plain ... | Done |
| T516 | A modelled thread walked end to end through the Hole panel: ThreadType, then Threaded, ... | Done |
| T517 | Engine: dependency-map.md never counts as outside a job's Touches; a hung test in job.p... | Done |
| T518 | Worker speed on a changing sync: ModelNames updates only the changed boards (~30 ms now... | Done |
| T519 | Probe: faster deep undo after opening without a big file: options (a background rebuild... | Done |
| T520 | Tidy batch: quick sections clear board_view's caches through one method (H490); viewpor... | Done |
| T521 | Rectangle, Circle and Polygon finish where you clicked, not at the last mouse move, thr... | Done |
| T522 | Retire worker/test_combos.py and worker/test_native.py into their scenarios, keeping th... | Done |
| T523 | Linked Move: a board moved by snapping to a face stays tied to it, with a preference to... | Done |
| T524 | Mirror's plane snaps to the middle planes of a group's or a selection's bounds, cycling... | Done |
| T525 | Drawing tools: Line's chord takes the axis arrows (one shared arrow-lock helper for Lin... | Done |
| T526 | Requests cleanup: selection.gd, properties_controller.gd, measure_box and mismatch_log ... | Done |
| T527 | Formula cells show each reference as a rounded coloured token, and the reference's ends... | Done |
| T528 | Holes on curved faces: a blind hole into a fillet face removes material (or is refused)... | Done |
| T529 | Small fixes: a face link's near face handles a size that grows toward negative; tests t... | Done |
| T530 | Hopper: when the codex-usage monitor is stale, ask Codex directly for its limits (accou... | Done |
| T532 | Row bugs from William's bundles: Make Unique on a supported array station jumps 365 mm ... | Done |
| T533 | Previews: Move's draft includes the mirrored follower (H658) and the face-to-face ties ... | Done |
| T534 | Test cull 2: fewer, faster tests at the merge gate (median 16 min to merge, was 9), by ... | Done |
| T535 | Study: why more jobs cross viewport and worker (20% vs 10%), what it costs (returns, ti... | Done |
| T536 | Briefs name the files a job really changes: automatic pairs, and script vs Sonnet vs co... | Done |
| T537 | Rows and copies: a piece pulled off a loose linked copy or a turned row is shared, not ... | Done |
| T538 | A rectangle, circle or polygon drawn on a board's face splits the face as Line's lines ... | Done |
| T539 | William's to-do page as a work session: grouped by what he'll be doing (in the app, loo... | Done |
| T541 | Grouped Undo, finished: a clicked Trim with several cutters is one Undo step, and group... | Done |
| T542 | Drawing set, second pass: every cut-list row on the sheets, mortise positions say where... | Done |
| T543 | Test and bug tools from the H766 digest: Option and Shift in the harness's tool clicks,... | Done |
| T544 | Move's preview shows a copied board's pieces: after double-clicking into one board of a... | Done |
| T546 | Cull the app's own tests: about 52,000 lines guard 59,000 of app; keep a check only if ... | Done |
| T547 | Trace where the bug jobs of 2026-12-20 and 21 came from | Done |
| T548 | Warn the integrator when a brief asks for something already done | Done |
| T549 | A normal FreeCAD save of an open model should update Napkin's model, not become a branc... | Done |
| T551 | Napkin and FreeCAD both changed: keep both, ask only on a conflict | Done |
| T554 | A copy taken out of a row and put back by Undo ignored the row's new spacing: its row p... | Done |
| T555 | Booleans from outside a row or group: a way to reach the shape inside, so every copy ge... | Done |
| T556 | Agents build three real things through the Napkin window: a 3D print part, a coffee tab... | Done |
| T557 | Keep a board's ties, sizes and links when it's trimmed | Done |
| T558 | A length change under a later fillet applies, and what was drawn on the end of a pull f... | Done |
| T559 | The drawing names each mortise, tenon, haunch and groove with its own size and place | Done |
| T560 | The Trim panel gets out of the way; 1-3/4 inch is read right; zoom to fit | Done |
| T561 | Joined pulls and second tenons on a rail's ends | Done |
| T562 | Redesign the Trim panel: good-looking, quick, and out of the way | Done |
| T564 | A Trim on one board of a row is refused as splitting it in two, though the extra piece ... | Done |
| T565 | The Properties of a row, group or mirrored pair list what was done to it from outside: ... | Done |
| T566 | A groove or other cut drawn the whole length of a board grows and shrinks with the board | Done |
| T567 | On a part's drawing sheet the end view is upside down against the front view, and the v... | Done |
| T571 | Napkin freezes for about 3 seconds a frame near a board with a curved side and drawings... | Done |
| T572 | Frame rate on screen (a preference) and in every feedback bundle, with what the slow fr... | Done |
| T573 | Shift+A and Shift+D turn the view the wrong way round; a drawing made of lines stays be... | Done |
| T574 | The grid on a curved face: round a full cylinder an even number of steps, pi*r to d; on... | Done |
| T575 | Draw on a curved face: a circle or any flat drawing lies on the plane touching the face... | Done |
| T576 | Closing a curve is hard: nothing pulls the pointer to its start (William, 2026-12-24); ... | Done |
| T577 | Astra's looks (William, 2026-12-24): carved shading on mouldings, quieter axes, an empt... | Done |
| T578 | Astra's motion (William, 2026-12-24): hover light spreads from the pointer and selectin... | Done |
| T579 | Snap only to boards near the pointer, and one owner for a board's face regions (efficie... | Done |
| T580 | Saves, projects and Properties stop working the same thing out twice: Plans page, row c... | Done |
| T581 | Prove a change faster: merges see what changed, test data mapped to its tests, held ans... | Done |
| T582 | FreeCAD rebuilds only the dress-up being put back, and ties read the board list once a ... | Done |
| T583 | Quicker crossing shapes, typed fillets and Rotate, and three suspected bugs: Guide's ax... | Done |
| T584 | Efficiency review, the later steps: finish a save in a separate process, open from a sa... | Done |
| T585 | Napkin doesn't see that a FreeCAD save changed only a drawing (I106's digest differs af... | Done |
| T586 | Assembly saves write only the parts that changed, after a pause; no model.glb at a save... | Done |
| T587 | Suspected faults the efficiency review found by reading: prove or clear each one, and f... | Done |
| T588 | The follower: design one idea for fits, ties, stops, tapes, trims and riding pieces (Wi... | Done |
| T589 | One table of commands that menus, toolbar, right-click and keys read (William, 2026-12-24) | Done |
| T590 | Each tool says what it is doing: the values it takes now, and its last action (William,... | Done |
| T591 | One place decides how a board looks and whether it can be clicked (William, 2026-12-24) | Done |
| T592 | Restore points: one idea for the six kinds of earlier version, and one wall (William, 2... | Done |
| T593 | Clear out what nothing uses, after proving it (efficiency review, William 2026-12-24) | Done |
| T594 | The follower, step 0: Untie works on every link it is offered for, every link has a nam... | Done |
| T595 | Fixes to our own tools from the worker feedback digest (H816) and H812's follow-ups | Done |
| T596 | Set up William's cloud reviews (/code-review ultra) once the simplification jobs are me... | Done |
| T597 | One failed check in a merge reruns itself, not the whole run; the idle check copes with... | Done |
| T598 | What the cloud review of the drawing tools found (24 Dec): a refused pull loses a drawi... | Done |
| T599 | What the cloud review of the shapes code found (24 Dec): a Cut made in FreeCAD stops mo... | Done |
| T600 | Tests where features meet: every action on every awkward model, with rules that always ... | Done |
| T603 | A model with a Plans page can never merge with a FreeCAD save; a chamfer refused though... | Done |
| T604 | Three faults the crossing test found (25 Dec): Python's words in the status line, a lef... | Done |
| T608 | The merge test in 30 seconds: one small check for every bug we've met (William, 25 Dec) | Done |
| T609 | Round things: an outline for balls and dowels, quicker meshes for big ones, two refusal... | Done |
| T610 | Scale a whole door: rows, mirrored pairs and tied boards scale together (H846's follow-up) | Done |
| T611 | Scale anything: real numbers where there are any, FreeCAD's own Scale where there aren'... | Done |
| T612 | Put a ball on a ball: snap to it, sink it, and have it follow (the stacking toy, 25 Dec) | Done |
| T613 | A step brought back from a side branch, and its menu (the stacking toy, 25 Dec) | Done |
| T614 | Pulling a hole's floor up joins it while the chip says Separate piece (the stacking toy... | Done |
| T615 | Edit the outline again: a spun piece's centre line stays as the way back into its drawi... | Done |
| T616 | A snap point hidden behind a ball can be caught as if it showed | Done |
| T617 | Tool fixes from the workers' notes: keep a failed gate's logs, limits that follow the l... | Done |
| T618 | Delete a step from Board history, keeping the steps after it | Done |
| T619 | Four small leftovers: a typed 0, Fillet with no edges, older balls tie when moved, a st... | Done |
| T620 | Napkin as a web page at ghostsofdone.com/napkin/, updated after each merge (William, 20... | Done |
| T621 | A faint grid on the plane you're drawing on, when it isn't the ground (William, 2026-12... | Done |
| T622 | Copying a row or a jointed piece copies what you see, and leaves the original alone (fr... | Done |
| T623 | A refused Trim leaves nothing behind, and a board that only touches doesn't stop it (fr... | Done |
| T624 | Revolve spins every outline it shows filled, and picks it by its middle (from the build... | Done |
| T625 | Double-click opens the outline of the face you clicked, on the copy you clicked, and de... | Done |
| T626 | Rotate turns the way you're pulling, shows its axis, and offers every copy (from the bu... | Done |
| T627 | A drawing plane stays until you change it, and every drawing tool locks one the same wa... | Done |
| T628 | Select everything, group everything, make all of it unique (from the builds, William 20... | Done |
| T629 | A hole says how far it is from two edges, and a guide starts on the edge you pressed (f... | Done |
| T630 | Nine small leftovers from the bookshelf and the stool (from the builds, William 2026-12... | Done |
| T631 | Cut boards off level with the ground, for splayed legs (from the builds, William 2026-1... | Done |
| T633 | Six bugs from the survey of hidden modes: stuck saving, a mirrored hole's board, a stuc... | Done |
| T634 | Move knows what it's moving and how as two named values, not five flags (William, 2026-... | Done |
| T635 | Push/Pull's five ways are one named value, not four flags (William, 2026-12-27) | Done |
| T637 | A wedge drawn with arcs on a round top can be pulled (William's feedback, 2026-12-27 09... | Done |
| T638 | Napkin finds and opens other programs on Linux, and names that keyboard's keys (William... | Done |
| T639 | The speckle on the Linux box's screen is gone from every material (William's feedback, ... | Done |
| T640 | A size typed with nothing picked never starts another tool, and four small things (Will... | Done |
| T641 | Pulling a slice of a circle, rectangle or polygon takes away the lines only that slice ... | Done |
| T642 | After a Union, Properties lists the joined pieces under a heading of what they were (Wi... | Done |
| T643 | An arrow turns a circle or polygon already started, and the next shape starts fresh, Re... | Done |
| T644 | A dish drawn down into a seat can be cut with Revolve (found trying H884 on the Mac, 20... | Done |
| T645 | The tests without a window take 10 minutes on the Linux box, not 34 (William, 2026-12-27) | Done |
| T648 | Ctrl+Z on Linux no longer turns Copy on or off in Move and Rotate (William, 2026-12-28) | Done |
| T649 | In the kitten game, a pull that snaps to the ground is taken back, so you can't pull a ... | Done |
| T651 | Trim skips a board that doesn't meet and says so, a part is called by its shape everywh... | Done |
| T652 | Clicking in with Select opens the outline on the copy you're in, and it shows on the ot... | Done |
| T653 | The web pages stop holding the program twice while loading, and sounds stop carrying a ... | Done |
| T654 | The web pages draw at two dots to a point on a phone, not three (William, 2026-12-28) | Done |
| T655 | FreeCAD's side reads only the files with actions in them when it starts (William, 2026-... | Done |
| T656 | The web pages bring FreeCAD's Python compiled and the worker's answers about its own co... | Done |
| T657 | One command measures the pages' and the app's memory and start time on this Mac (Willia... | Done |
| T658 | Move slides on the plane you face, not always the ground, and lets go of axes and edges... | Done |
| T660 | Push/Pull: a pull aimed at a board's top stops at the side it reaches first, not refuse... | Done |
| T661 | Kittens keep dropping until four have eaten, and the level strip goes | Done |
| T662 | A kitten falls when its board goes, pops out of a new solid, and finds its way up stairs | Done |
| T663 | A rectangle drawn from a board's edge outwards pulls up into a board | Done |
| T665 | Napkin's web page fits a phone held upright | Done |
| T666 | A new group stays selected, and boards can be grouped inside a group | Done |
| T667 | Exports wait for the last action, shallow arcs look round, and Shift+Z allows for Prope... | Done |
| T668 | A drag after a tap always ends the rectangle (circle, pull, move), and a rectangle may ... | Done |
| T669 | Move on a plane: Tab steps only through snap points that can matter there | Done |
| T670 | The Linux box can build, try and publish Napkin's web page after a push, as the Mac doe... | Done |
| T671 | Speak a feedback note instead of typing it: the feedback window records and this comput... | Done |
| T672 | A debug mode for the tutorial: go between levels, talk while showing views, build level... | Done |
| T673 | Research the best game and software tutorials for ideas for ours, by Codex (William, 20... | Done |
| T674 | Fewer tools on a phone: the ones the tutorial uses, and the rest behind More (William, ... | Done |
| T675 | Union, cuts and drawings that failed while William made a printed part (William's notes... | Done |
| T676 | Fillets and chamfers that refused, and the wrong reason they gave (William's notes, 202... | Done |
| T677 | Add and remove edges and faces of a fillet or chamfer after it's made (William's notes,... | Done |
| T678 | Guides and snaps that missed or went another way (William's notes, 2026-12-29) | Done |
| T679 | A typed minus that didn't go back, a push that switched direction, and measurements wit... | Done |
| T680 | ⌘S names the file, a print says where it is, and panels don't overlap (William's notes,... | Done |
| T681 | Undo and redo under the left hand (William's notes, 2026-12-29) | Done |
| T682 | Fingers move the view on Napkin's own page too, as in the tutorial: pinch, two-finger t... | Done |
| T683 | Push/Pull along a chosen axis with the usable left-hand keys lit. | Done |

## Details

The full text of long archived decisions; the table row is the summary. Sorted by ID.
