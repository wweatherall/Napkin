# Shop Sketch decision log

The live half of the decision log (P09, P23): what holds now. Each ruling (principle `G` or decision `A`, `D`, `I`,
`M`, `P`, `U`, `W`, ...) lives in its own file at `03_Past_Decisions/rulings/<ID>.md`, except `Subject: Process`
rulings, which live in `comitatus/03_Past_Decisions/rulings/<ID>.md` (T146); every ruling stays in its folder even
when Superseded (P01). This file keeps generated indexes (`Subjects`, `Principles`, `Decisions`), plus `Open questions`,
`Work list`, generated `Tunables`, and `Details` (for `Q`/`T`). [decision-archive.md](decision-archive.md) keeps the index of
Superseded rulings, decided questions, and done Work list items. Read a ruling with
`python3 "$COMITATUS"/09_Tools/engine/log.py show I34` (or open `03_Past_Decisions/rulings/I34.md`). Before 2026-11-21 it was a claude.ai
Sheet (revision 83 was the last); git history has every earlier export.

comitatus/09_Tools/engine/sort_decision_log.py keeps it tidy (the pre-commit hook runs it whenever `decision-log.md`,
`decision-archive.md`, or `03_Past_Decisions/rulings/` is committed): ruling rows in tables are moved into
`rulings/<ID>.md`, Q/T tables and Details sort by ID, archival Q/T rows move to the archive with their Details, and
the generated indexes (`Subjects`, `Principles`, `Decisions`, `Superseded decisions`) are rebuilt from the ruling
files. A new decision names a subject from `Subjects` and the principle(s) it follows (`G01 ...`), or `—` if none
fits yet; a new subject is a new row in the `Subjects` index. Its `--check` reports what it can't fix.

New IDs (T74): a branch never takes a number. It writes a placeholder, the kind's letter, "-new-" and its own count
(I-new-N, T-new-N, Q-new-N, H-new-N, G-new-N; examples in prose keep the letter N, a digit makes a placeholder),
and the integrator runs comitatus/09_Tools/engine/number_ids.py on main at merge, which gives each the next free number across all
files and everywhere it's cited.

comitatus/09_Tools/engine/log.py (T92) does this bookkeeping: `add <kind> "<text>" --subject S --principles G01` writes a ruling file
(or Q/T row) with the right number or placeholder, dated and indexed (for principles at either level, use
`comitatus/09_Tools/ADD_A_PRINCIPLE.py`); `set <ID> --status S [--where ...] [--rel ...]` updates a ruling's status line without hand-editing; `note T66 "<text>"` appends to a Work list row's last column;
`show <subject|ID>` prints that subject's index + rulings, or an ID's ruling file + named principles (`--top`: this top).

Rule P01: a new decision that contradicts an old one gets a new ruling naming the old ID; the old ruling is marked
`Superseded` (`log.py set <ID> --status Superseded`), never deleted. Ask William before countermanding an Active
decision. Principles follow the same rule, and a group of decisions is folded into its principle only with
William's OK, one group at a time (P23).

## Subjects

One subject per decision; the Decisions column is generated.

| Subject | Covers | Decisions |
|---|---|---|
| Product | What Shop Sketch is for and the feel it aims at. | I01, I134, P04, P51 |
| Architecture | The processes, the worker link, the app and the code's main boundaries. | A02, A03, A06, A08, A09, A27, A29, A30, A31, A33b, A34, A35, A40, A54, A59, A78, A79, W13 |
| Files, saving and undo | The .FCStd model and its journal, saving, opening, undo and redo. | A21, A23, A25, A28, A36, A39, A41, A43, A44, A45, A47, A48, A60, A62, A63, A64, A65, A66, A67, A68, A69, A70, A71, A74, A75, A76, A77, I38, I42, I54, I55, I78, U01, U02, U03, U04, U06, U07, U08, U09, U10 |
| Drawing tools | Rectangle, Circle, Line: how a drawing gesture starts, follows and ends. | A51, A58, A61, A73, I02, I09, I11, I43, I44, I49, I50, I51, I58, I60, I61, I64, I65, I71, I73, I81, I88, I89, I90, I92, I93, I94, I95, I98, I105, I118, I119, I122, I128, I129, I131, I132, I137, I144, I145, I146, I159, I160, I161, I162, I163, I166, I167, I168, I169, I171 |
| Push/Pull | Extruding, cutting, and fitting a board's end to another board. | I05, I08, I23, I24, I34, I40, I41, I45, I56, I74, I75, I76, I77, I110, I111, I117, I123, I125, I126, I147, I150, I153, I155, I157, I165 |
| Move, copies and arrays | Move, linked copies, arrays, mirrors, components and assemblies. | A10, A11b, A26, A52, A55, A56, A57, I10, I13b, I14, I15, I16, I20, I21, I25, I28, I32, I46, I52, I53, I66, I69, I80, I82, I83, I84, I100, I101, I102, I103, I107, I115, I116, I121, I124, I133, I135, I136, I138, I139, I140, I141, I142, I170, I173 |
| Snapping | Points, edges, axes and the grid, shared by every tool. | I03b, I18, I19, I104, I109, I112, I152, I164 |
| Measurements | Typed values, units and the measurements box. | I35, I48, I57, I59, I62, I67, I70, I108, I143 |
| View and look | Camera and input devices, panels, the Mac look, lines, lighting, hiding. | I22, I30, I31, I36, I37, I63, I85, I86, I87, I96, I97, I113, I114, I148, I149, I151, I154, I156, I158, I172, U05, W10, W11, W12, W14, W16, W17 |
| Feedback | The confirmation wave and what colours mean. | I06, I79, W01, W02, W03, W04, W05, W06, W07, W08, W09, W15 |
| Materials | Wood cards, grain and painting. | A05, I91, M01, M02, M03, M04 |
| Output | Drawings, cut lists and renders. | A07, D01, D02, D03, D04, D05, D06, D07, I106, P06 |
| Process | How the agents work, test, merge and record decisions. | P01, P02, P03, P07, P14, P15, P16, P17, P19, P20, P21, P22, P23, P24, P25, P26, P37, P38, P39, P40, P41, P42, P43, P44, P45, P46, P47, P49, P52, P53, P54, P56, P57, P58, P60, P61, P62, P63, P64, P65, P66, P69, P70, P71, P73, P74, P75, P78, P79, P80, P84, P85, P86, P87, P88, P89, P90, P91, P92, P93, P95, P96, P97, P98, P99, P100, P102, P103, P104, P105, P106, P107, P108, P109, P110, P111, P112, P113, P114, P115, P116, P117, P118, P119 |

## Principles

Each states one idea; its file is `03_Past_Decisions/rulings/<ID>.md` (`python3 tools/log.py show G01`). William reviewed and approved them 2026-11-22 (G04 split into G04 and G13).

| ID | Principle | Status |
|---|---|---|
| G01 | Feel first: a draft appears the moment you act and input never waits on FreeCAD; FreeCA... | Active |
| G02 | The .FCStd file is the model: every action becomes ordinary, editable FreeCAD features,... | Active |
| G03 | Work as SketchUp does, and as a Mac app does, unless there's a reason not to; a decisio... | Active |
| G04 | Relationships stay live: copies, arrays, mirrors and fits follow later edits, and you c... | Active |
| G05 | One key per idea, meaning the same thing in every tool. | Active |
| G06 | Typed values follow what you're doing: the direction you drag, and the model's units fo... | Active |
| G08 | Refer to geometry by position and direction, never by FreeCAD's internal element numbers. | Active |
| G09 | Never lose work: always saved, atomically, and undo crosses sessions without hiding cha... | Active |
| G10 | A rejected action says why, shows itself being undone, and leaves nothing behind. | Active |
| G12 | Work splits by files, or by parts of a file, and one integrator merges, numbers and keeps... | Active |
| G13 | Show what an edit will change before it does. | Active |
| G14 | The FreeCAD file reads like a person made it: human-readable, editable there, and built... | Active |
| G17 | Log important decisions for future guidance. | Active |
| G18 | Correct code comes from design first, tests second. | Active |
| G19 | Use testing when building features. | Active |
| G20 | Colours have a visual language: one meaning per colour. | Active |

## Decisions

Active and Tentative decisions, grouped by subject. A long one has its full text under Details (`### <ID>`).

### Product

| ID | Decision | Status |
|---|---|---|
| I01 | Tool-first, no modes. | Active |
| I134 | Napkin stays cross-platform, Linux included, for now (William, 2026-12-21): no macOS-on... | Active |
| P04 | Product direction: fast, direct, SketchUp-like modelling with a real, editable FreeCAD ... | Active |
| P51 | The app is named Napkin (replacing the working names Shop Sketch and FretchUp). | Active |

### Architecture

| ID | Decision | Status |
|---|---|---|
| A02 | FreeCAD runs as a long-running headless worker on localhost (newline JSON over TCP). | Active |
| A03 | Faces are referenced by geometry {body, normal, point}, never by FreeCAD face numbers. | Active |
| A06 | The front end (viewport + tools) is built in Godot 4.6. | Active |
| A08 | Don't port FreeCAD's renderer to Metal/bgfx; design within its limits (few objects, lig... | Active |
| A09 | Model space is Z-up millimetres; Godot is Y-up metres; convert only at the boundary. | Active |
| A27 | Shop Sketch starts its own FreeCAD worker, checks it every second and restarts it if it... | Active |
| A29 | The worker writes a mesh file per changed board (triangles, normals, FreeCAD's exact ed... | Active |
| A30 | Shop Sketch is a Mac app (tools/build_app.sh → dist/Shop Sketch.app) with native menus ... | Active |
| A31 | A document controller owns the model path, the action list, request numbering, worker s... | Active |
| A33b | Split geometry presentation (drafts, confirmed boards, highlights, waves, caches) and s... | Active |
| A34 | Tools and worker actions register themselves: each viewport/tools/*_tool.gd declares a ... | Active |
| A35 | A protocol version: hello carries protocol (an integer, 1 now), defined once on each si... | Active |
| A40 | All tools receive only ToolContext at setup. | Active |
| A54 | Each board is a PartDesign Body (sketches placed by Placement, never attached to genera... | Active |
| A59 | Napkin's old board layout (App::Part + Part::Extrusion boards, their Part::Cut/MultiFus... | Active |
| A78 | A big doubly curved face (a ball, a turned or lofted one) is meshed coarser: its sag is... | Active |
| A79 | A solid made by FreeCAD's boolean is checked before it is shown, and a ball leans out o... | Active |
| W13 | One FreeCAD worker serves every window, each on its own document. | Active |

### Files, saving and undo

| ID | Decision | Status |
|---|---|---|
| A21 | The FreeCAD file (.FCStd) is the model. | Active |
| A23 | Each action is one FreeCAD undo transaction. | Active |
| A25 | Opening a Shop Sketch file adopts its journal, so undo works across sessions. | Active |
| A28 | FreeCAD keeps only 20 undo steps; the 21st undo in a row rebuilds the model from the jo... | Active |
| A36 | When FreeCAD saves a model while Shop Sketch still has actions pending: Shop Sketch sto... | Active |
| A39 | When the actions pending under A36's 'FreeCAD saved this model' question land while it ... | Active |
| A41 | The worker turns off FreeCAD's backup files only for the moment of its own save and the... | Active |
| A43 | Until William says otherwise, a change to the op format may break old files: instead of... | Active |
| A44 | One file per model, saved atomically: Napkin writes a copy and swaps it in after a quar... | Active |
| A45 | The model file keeps one op list: its journal (NapkinJournal, ops with their results). | Active |
| A47 | Whatever holds an object holds its position; the main object inside sits at 0,0,0. | Active |
| A48 | A board pulled from another board's face is placed relative to that face, since it beco... | Tentative |
| A60 | A save keeps one checkpoint inside the .FCStd (NapkinCheckpoint.FCStd, stored, named in... | Active |
| A62 | Assembly mode is a separate app, Napkin Assembly, launched from its own icon, that feel... | Active |
| A63 | In assembly mode a link is directional, from the face you pulled to the object you pull... | Active |
| A64 | In assembly mode every independent part is its own file from the moment you make it: a ... | Active |
| A65 | A part file from an assembly-mode project opens in plain Napkin while its project is cl... | Active |
| A66 | In assembly mode a component inside a component is a sub-assembly: the outer component ... | Active |
| A67 | In assembly mode two projects may use the same part file, and editing it in either chan... | Active |
| A68 | In assembly mode each sub-assembly gets its own master sketch, kept with that sub-assem... | Active |
| A69 | In Napkin Assembly, an edit made to a part file in FreeCAD comes back into Napkin: into... | Active |
| A70 | When a FreeCAD edit comes back into Napkin as its own actions, Napkin rebuilds the file... | Active |
| A71 | A FreeCAD save that mixes changes Napkin can take in with one it can't (e.g. | Active |
| A74 | When Napkin and FreeCAD have both changed a model since FreeCAD opened it, Napkin keeps... | Active |
| A75 | An Assembly's part files are written a few seconds after you pause, after the model its... | Active |
| A76 | model.glb is no longer written when a model saves; it is made when something asks for i... | Active |
| A77 | Napkin doesn't carry code for files an older Napkin saved: a change of format may break... | Active |
| I38 | Redo: Edit > Redo, ⇧⌘Z or the toolbar button; linear until U01 (a new action ends it). | Active |
| I42 | A board's name in FreeCAD's tree is 'Board 3' for b3 (copies, mirrors and made-unique b... | Active |
| I54 | When a save fails, the save indicator says "Couldn't save: <reason>" (in Saved's place,... | Active |
| I55 | Closing a window whose latest revision isn't saved waits for it; if the save fails, a d... | Active |
| I78 | New and Open start in 04_Napkin_Drawings/ (William's own models) while the open model i... | Active |
| U01 | Undo keeps the paths you leave: a new edit after undoing starts a branch and the old pa... | Active |
| U02 | Branch-safe identities: no new board, rectangle or hole reuses an ID a kept branch uses... | Active |
| U03 | Merging branches, conservatively: an explicit command with a preview that keeps both or... | Active |
| U04 | Component history: selecting an object shows the history of edits to it, and you can mo... | Active |
| U06 | Board history and cmd-Z: cmd-Z works as normal unless you have clicked through a board'... | Active |
| U07 | Global history panel (U01's panel): docked left by default, and can be docked elsewhere. | Active |
| U08 | A typed correction (Move, Rectangle or Rotate's after-the-fact value) changes its own m... | Active |
| U09 | Apply a branch: right-click a step on a greyed-out history branch (Model history, and a... | Active |
| U10 | The history panel reopens a model exactly as you left it (William, 2026-12-21): the bra... | Active |

### Drawing tools

| ID | Decision | Status |
|---|---|---|
| A51 | A board and the piece pulled off its face act as one unit from outside: mirror, flip an... | Active |
| A58 | A Push/Pull cut goes through the component it's drawn on and no further: on a single bo... | Active |
| A61 | A shape pulled off a board's face makes a separate piece of wood by default, a board of... | Active |
| A73 | A separate piece pulled off a board that has linked copies (an array member, or a loose... | Active |
| I02 | Core loop is Rectangle → Push/Pull. | Active |
| I09 | A rectangle drawn on a face may overhang the face's edges; the whole rectangle is extru... | Active |
| I11 | Tools act on what you can see when you start. | Active |
| I43 | Rectangle, Push/Pull and Move start on the press and follow the cursor at once. | Active |
| I44 | Drawing a rectangle's second corner ignores a point snap that would leave a side at zer... | Active |
| I49 | Shapes beyond rectangles (Codex S08): Circle first, then Line and closed outlines, then... | Active |
| I50 | The Circle tool's key is C (as in SketchUp); its toolbar segment is "Circle", tooltip "... | Active |
| I51 | Lines split faces (as in SketchUp): a line drawn across a face divides it into regions;... | Active |
| I58 | Line tool: key L. | Active |
| I60 | Arc tool: key A, two kinds; pressing A again while it is active switches between them, ... | Active |
| I61 | An arc started on a corner, where two edges of a face or profile meet, defaults to tang... | Active |
| I64 | Rotated Rectangle and Polygon (T84): pressing R again while Rectangle is active toggles... | Active |
| I65 | Numbers typed after creating a rectangle, before any other action, alter that rectangle... | Active |
| I71 | A corner fillet radius too big for the corner's edges (typed 50r on a corner) leaves th... | Active |
| I73 | Before a Polygon gesture the measurements box is the side count: a number typed there s... | Active |
| I81 | Drawn edges select one at a time, as they were drawn (H211 kept). | Active |
| I88 | Corner arcs tug harder and repeat: the tangent end and the tangent bulge of an arc on a... | Active |
| I89 | Corner-arc guide lines: while drawing a 2-Point arc on a face that has a corner arc alr... | Active |
| I90 | Guide lines (construction lines, as SketchUp's Tape Measure makes): grey dashed like dr... | Active |
| I92 | Corner-arc guide lines (I89) show only while the cursor is on the same face as a corner... | Active |
| I93 | Selecting edges and faces, like SketchUp groups: from outside, a click picks the board ... | Active |
| I94 | Fillet (T108): FreeCAD's own fillet, exact and editable. | Active |
| I95 | Solid tools, SketchUp style: with two or more boards selected, Union joins them into on... | Active |
| I98 | Edge profiles (router-style): beside Fillet and Chamfer, the Fillet tool offers a profi... | Active |
| I105 | Guide copies (William, 2026-12-08): after the Guide tool offsets a guide line from an e... | Tentative |
| I118 | Inside a straight row, a separate piece joins the row's definition: an App::Part of the... | Active |
| I119 | Modifier keys, for every tool: Option is a tap that switches what you're making for thi... | Active |
| I122 | Solid tools with an array picked as the cutter: every member of the array cuts, the way... | Active |
| I128 | Trim opens a panel with two lists, Cutter and Loses material, and a Cut button to their... | Active |
| I129 | Clicked boards then Trim cuts at once: every board but the last cuts the last (I95). | Active |
| I131 | Chamfer and Fillet have three runs: Edge (one edge of the board, end to end), Tangent r... | Active |
| I132 | Guide copies come back in one Undo (William, 2026-12-21): a guide and the copies typed ... | Active |
| I137 | Retype the last shape (William, 2026-12-21): right after a pull or a shape finishes, a ... | Active |
| I144 | Fillet, Chamfer and the profiles, presets and custom ones alike, are one edge tool with... | Active |
| I145 | A Trim is one more step in the board's own Body, 'Trim by <cutter>', so the board keeps... | Active |
| I146 | From outside a row, group or mirrored pair, Union, Subtract, Intersect and Trim change ... | Active |
| I159 | Revolve spins a whole drawing, every stroke that touches, split by its centre line. | Active |
| I160 | Esc only stops an action that isn't finished (a drag, a length being typed, a shape hal... | Active |
| I161 | A double-click always goes one level in: a group, a board, then the drawing that made t... | Active |
| I162 | In an open drawing every finished change counts at once: letting go of a point, or Retu... | Active |
| I163 | Esc while drawing a Curve keeps it as far as it was clicked, open, and leaves the tool ... | Active |
| I166 | A drawing plane you lock or tilt stays until you change it or press Esc, in every drawi... | Active |
| I167 | A plane that Line or Arc turns to by itself ends with that shape: for Line the whole ch... | Active |
| I168 | With nothing left to cancel, let go of or clear, Escape goes back to Select, in every t... | Active |
| I169 | After the first click of a Circle, Polygon or Rectangle, an arrow stands the shape on t... | Active |
| I171 | A Trim leaves out a board that only touches or meets nothing, cuts the rest, and says t... | Active |

### Push/Pull

| ID | Decision | Status |
|---|---|---|
| I05 | Pushing an existing face always edits that board, never makes a new one. | Active |
| I08 | FreeCAD rejects a push/pull that does nothing: a cut that doesn't reach the board, a me... | Active |
| I23 | Pushing in snaps to the faces behind (back face, pocket floor), measured through the bo... | Tentative |
| I24 | A cut that ends at the opposite face is a through-cut in FreeCAD: its length is an expr... | Tentative |
| I34 | Pushing a piece toward another has three snaps: first contact, the near surface (scribe... | Active |
| I40 | A push or a Properties dimension made up to another board's face stays tied to that fac... | Active |
| I41 | Pulling into another board's face (Push/Pull or a Properties fit) has three end conditi... | Active |
| I45 | Pushing in snaps to a face behind only when the cursor is nearer to it on screen than t... | Active |
| I56 | In Push/Pull, ⌥ Option is the one key for how the pushed end meets what it hits: on a f... | Active |
| I74 | push_pull's jobs split into their own ops: a face's end fitted to another board's edge ... | Active |
| I75 | A fit names its target face by geometry, {normal, point} in world mm, as every other op... | Active |
| I76 | A fit stays live when its target board is flipped, mirrored or rotated: it follows the ... | Active |
| I77 | When the exact face a fit points to is cut away or deleted, the fit detaches (it doesn'... | Active |
| I110 | Feature order (T415): in a board's FreeCAD Body, screw holes go last, fillets, chamfers... | Active |
| I111 | A share of the way to a linked face (T345) can be any number but 0, as the arithmetic s... | Active |
| I117 | Push/Pull meeting another board: the mouse picks the target board, its face and the dep... | Active |
| I123 | A pull starts as the last pull made: Join or Separate, including a ⌥ flip, carries to t... | Active |
| I125 | Boards drawn against other boards are tied to them, without asking (fits, I41/I74-I77):... | Active |
| I126 | Move's preview of a board others are tied to is a preference (ties section, move_previe... | Active |
| I147 | What stands on the end of a pull goes with that end when a size changes: a drawing on i... | Active |
| I150 | A drawing whose two ends are both on the pull, a groove the whole length of a board, go... | Active |
| I153 | A flat drawing on a curved face (one that curves one way) lies on the plane touching th... | Tentative |
| I155 | A follower lets go when the face it follows is cut away, however evenly: a strip cut of... | Active |
| I157 | Scale does what it's told: bigger or smaller along one, two or all three axes, everythi... | Active |
| I165 | Several boards scaled at once scale as one thing: a row's spacing, a mirror's plane, tr... | Active |

### Move, copies and arrays

| ID | Decision | Status |
|---|---|---|
| A10 | Mirrored copies are live FreeCAD Part Mirror features: they follow every later edit of ... | Active |
| A11b | A mirrored copy and its original form a mirror group you enter by double-clicking (like... | Active |
| A26 | A component instance is mirrored through a Part::Compound wrapper between the instance ... | Active |
| A52 | Operations stack like FreeCAD's feature tree: from outside an array or component, a pie... | Active |
| A55 | A row is registered as a native array; once you move a copy on one of the other two axe... | Active |
| A56 | A row of a board is a PartDesign LinearPattern in its Body (Spacing for Nx, Extent for ... | Active |
| A57 | On a single-board row, a cut or joined pull made from outside is a PartDesign feature a... | Active |
| I10 | Copies are moved, not mirrored (SketchUp's default). | Active |
| I13b | A typed mirror distance runs from the face you clicked to the plane. | Active |
| I14 | Move (M), SketchUp style: pick a point, arrows lock axes, click or type a distance. | Active |
| I15 | Shift without copy flips the board itself (keeps its ID); Option + Shift makes a linked... | Active |
| I16 | Axis-locked moves follow the closest point on the locked axis to the cursor; when you'r... | Active |
| I20 | Tapping an arrow key cycles: lock to that axis → lock to the plane perpendicular to it ... | Active |
| I21 | Move on a hole's wall grabs the hole (violet): move it on its board, or Option-copy it ... | Active |
| I25 | Arrays and mirrors stay relationships. | Active |
| I28 | Editing a linked component changes its siblings. | Active |
| I32 | An array works like a component you enter: from outside a click picks the whole row; in... | Active |
| I46 | Inside an entered component or array, deleting a member preserves the others; if it was... | Active |
| I52 | Copying a whole assembly makes a new assembly of linked boards; 3x and /3 make rows of ... | Active |
| I53 | Inside an entered assembly row, moving a copied assembly detaches that whole assembly's... | Active |
| I66 | Typing an array count (Nx, xN, *N, /N) during a Move previews the array live before cli... | Active |
| I69 | Double-clicking a linked component (board family) enters and isolates it like an assemb... | Active |
| I80 | A drawing drawn on a board face stays attached to that board while a move keeps it on t... | Active |
| I82 | Components and arrays of linked copies, the SketchUp way (all copies linked, Make Uniqu... | Active |
| I83 | Moving a copy out of a row keeps it a FreeCAD array, read from the file, where FreeCAD ... | Active |
| I84 | Pressing M with something selected picks it up at once: the corner nearest the cursor (... | Active |
| I100 | A Union of boards that don't touch makes a Component of them (one App::Part with each b... | Active |
| I101 | Moving a board that has a live fit along its fit axis stretches it: the fitted end stay... | Active |
| I102 | Rotate turns only Placements; a live fit follows a turn of its board or its target, and... | Active |
| I103 | One kind of group, no separate Component or Assembly: (1) a cut reaches every board of ... | Active |
| I107 | Snap cycling in Move, Copy and Mirror: Tab (Shift+Tab back; chosen after the H538 key audit) cycles w... | Active |
| I115 | Clicking out of an edit level: a plain click on empty space leaves every entered level ... | Active |
| I116 | Mirror's arrow lock: while Move mirrors boards, an arrow locks the mirror plane's axis ... | Active |
| I121 | In Move, pressing M again toggles Mirror (Move ↔ Mirror), as L, A and F switch their to... | Active |
| I124 | Adding to one member of a linked row: from outside the row, a pull adds to that board a... | Active |
| I133 | A tie breaks when its own value is changed in FreeCAD (William, 2026-12-21): if a FreeC... | Active |
| I135 | Make Unique on a piece makes its board and the board's pieces unique together (William,... | Active |
| I136 | Copying one member inside a row adds one point to the row (William, 2026-12-21): the ro... | Active |
| I138 | A mirrored pair behaves as a row or group does, in outside edits and whole turns: from ... | Active |
| I139 | A group made into a row is one FreeCAD array of the whole group, like any other row, wh... | Active |
| I140 | A mirrored copy can be made unique: a board with the original's features mirrored takes... | Active |
| I141 | A board that leaves a row which another board has trimmed whole keeps its trim. | Active |
| I142 | Inside a row, Rotate (Q) turns one copy alone, whichever copy it is; it leaves the row,... | Active |
| I170 | Rotate: a typed angle goes the way the preview is going and a minus reverses it, also w... | Active |
| I173 | A free move slides on the plane you face: the ground, unless you see it nearly edge on ... | Active |

### Snapping

| ID | Decision | Status |
|---|---|---|
| I03b | Rectangle and Push/Pull snap with Move's engine (inference.gd): endpoints, then midpoin... | Tentative |
| I18 | Soft axis inference: drag within 8° of an axis's on-screen direction and the move stick... | Active |
| I19 | Grid snapping snaps the distance travelled, not the position; point snaps (endpoint/mid... | Active |
| I104 | Middle snapping (William, 2026-12-08: 'snapping to the middles of pieces, middle to mid... | Tentative |
| I109 | Grid snap catches a coordinate only within a third of the grid step of a grid line (per... | Active |
| I112 | However coarse the grid step, a grid line catches a point only within EDGE_PX screen pix... | Active |
| I152 | On a curved face the grid along the curve is measured on the wood: an open curve counts... | Active |
| I164 | While a shape is drawn off the ground, a faint grid lies on its plane from the start to... | Active |

### Measurements

| ID | Decision | Status |
|---|---|---|
| I35 | In a typed measurement a minus always subtracts (1-1/2" is 1/2 inch); mixed numbers and... | Active |
| I48 | Delete / Backspace belong to the measurements box once you click it or type, even after... | Active |
| I57 | Lengths are shown in the model's units, picked in a Units menu: Feet and inches (8' 3 1... | Active |
| I59 | A bare number typed in the measurements box (no unit) is in the model's display units (... | Active |
| I62 | A model with no units saved in it (made before T66, or its saved value unreadable) open... | Active |
| I67 | A document with no units explicitly set yet (new model or pre-T66 model without saved S... | Active |
| I70 | On a first-ever typed length with no unit suffix (no preferences.json units.default, no... | Active |
| I108 | A bare number takes the model's units in Properties length cells too, and wherever it i... | Active |
| I143 | The first measurement typed in a model sets how you write measurements in it: its unit ... | Active |

### View and look

| ID | Decision | Status |
|---|---|---|
| I22 | Trackpad: two fingers orbit (same speed as a mouse drag), Shift + two fingers pan, pinc... | Tentative |
| I30 | The mouse wheel zooms by how much you scrolled (Godot's scroll amount), not a fixed ste... | Active |
| I31 | Mac-like interface: system font, a segmented-control toolbar, a quiet status bar, a rou... | Tentative |
| I36 | A Properties panel shows FreeCAD's own values for the selected piece and its features; ... | Active |
| I37 | Hide and unhide, SketchUp style: H hides, Shift+H unhides all, View > Hidden geometry g... | Active |
| I63 | Preferences are a JSON file for now (a Mac window later, T111): user://preferences.json... | Active |
| I85 | Colours have one meaning each: blue is selected (a selected board or drawing, what's un... | Active |
| I86 | Ties show as a chain: when faces are tied (a fit, a push or cut made up to a face), a s... | Active |
| I87 | Seeing what you've selected (T181's mock-up): the trail of where you are (Model, then e... | Active |
| I96 | Toolbar icons (William's picks, 2026-12-06): Opus for Select, Line, Push/Pull, Move, Un... | Active |
| I97 | Tool variants are picked from a small down arrow beside the toolbar button, on four too... | Active |
| I113 | A zoom in keeps the point under the cursor under it, even where the distance stops at i... | Active |
| I114 | Right-click in the view opens a menu: a right press and release with no motion between ... | Active |
| I148 | Properties of a row, group or mirrored pair list what was done to one board alone, unde... | Active |
| I149 | Tie chains show only for the board you are on: selected or under the pointer, on either... | Active |
| I151 | Left-hand keys mode: keys are physical places, not letters, with two labelled exceptions | Active |
| I154 | Light on highlights: under the pointer a board is faint blue (16%), selected it is the ... | Active |
| I156 | The toolbar keeps every tool's button; a window too narrow for one row wraps the traili... | Active |
| I158 | A round board has an outline: a line where its surface turns away from you, drawn exact... | Active |
| I172 | A part nobody named is called its shape and number (Cylinder 5, Board 3, Hexagonal pris... | Active |
| U05 | The toolbar shows icons, not words, for density; each tooltip gives the tool's name and... | Active |
| W10 | Lighting toned down (filmic tone mapping, lower sun and ambient). | Active |
| W11 | Highlights and drafts that lie on a face are drawn with a small depth bias in their sha... | Active |
| W12 | Lines are anti-aliased strips a fixed width on screen (edges 1.5 pt, grid 1 pt, axes 1.... | Active |
| W14 | H059 may replace raw IDs with readable board names in main.gd and selection.gd status m... | Active |
| W16 | Carved light and quiet axes, both switchable in Preferences: a sloping face is toned by... | Active |
| W17 | Every link (formula, fit, tie, stop, tape, trim) is drawn in one colour, teal to begin ... | Active |

### Feedback

| ID | Decision | Status |
|---|---|---|
| I06 | A rejected operation is removed from the op log after its red wave; the reason stays in... | Active |
| I79 | A drawing's Properties will let you edit it (native drawing edits), with the most signi... | Active |
| W01 | Every push/pull plays a colour wave that starts where the cursor finished the operation. | Active |
| W02 | Cuttlefish look: a noise-wobbled front with pigment cells blooming just ahead of it. | Active |
| W03 | Softer: one smooth, noise-blurred front (~5 cm) and round blurry pigment cells at 40% s... | Active |
| W04 | Wave starts immediately (optimistic). | Active |
| W05 | New boards start translucent amber. | Active |
| W06 | Accepted: the wave completes into the real material. | Active |
| W07 | While waiting, the front breathes: it glides between 30% and 60% of its travel, ~2.6 s ... | Active |
| W08 | Breathing never changes colour or pigment; only the front moves. | Active |
| W09 | Front motion is smooth to the 2nd derivative: position, speed and acceleration are all ... | Active |
| W15 | When FreeCAD refuses an action, the boards that depended on it turn red too, even when ... | Active |

### Materials

| ID | Decision | Status |
|---|---|---|
| A05 | Material lives in a metadata field, never in part names. | Active |
| I91 | T is the Guide tool (SketchUp's Tape Measure gesture, I90); Turn grain 90° moves to Shi... | Active |
| M01 | Materials are assigned in Godot and carried through the FreeCAD model into the eventual... | Active |
| M02 | Material handling understands grain direction: material identity and orientation are pr... | Active |
| M03 | Materials are FreeCAD material cards. | Active |
| M04 | Wood data from the Wood Handbook GTR-190 ch. | Active |

### Output

| ID | Decision | Status |
|---|---|---|
| A07 | Blender is used only for final renders. | Active |
| D01 | Shop drawing: A3, 1:10, third-angle projection, overall dimensions, cut list grouped by... | Active |
| D02 | Cut-list sizes are each board's bounding box in its own frame. | Tentative |
| D03 | The toolbar's Drawing button becomes Export, with a down arrow like Solid and Group (H3... | Active |
| D04 | Shop drawing on Letter by default; Tabloid, A4 or A3 picked under Export, remembered. | Active |
| D05 | Drawings are a set: one sheet of the whole assembly with its overall dimensions, then o... | Active |
| D06 | Drawing sheets give the three views the main area and the isometric a corner: sheet 1 h... | Active |
| D07 | An export belongs to the model it was asked for. | Active |
| I106 | Plan pages live in the model's own .FCStd: the worker keeps any TechDraw page it finds ... | Active |
| P06 | Main output: a buildable design: plans, a render, and possibly a cut list. | Active |

### Process

| ID | Decision | Status |
|---|---|---|
| P01 | This log is the reference. | Active |
| P02 | Test hooks (forced rejection, worker delay_ms, --fxtest/--breathtest) are for testing o... | Active |
| P03 | Recordings use --true-latency: each FreeCAD reply is held until the video clock has run... | Active |
| P07 | Two kinds of test: feature tests check answers against FreeCAD with no window (featuret... | Active |
| P14 | The work board: BOARD.md at the top of the repo lists each agent's next job and notes f... | Active |
| P15 | The agent startup report is `python3 tools/startup.py [IDs]`: checkout and worktrees, r... | Active |
| P16 | One Claude session is the integrator: it keeps the Work list and the board, hands out j... | Active |
| P17 | Workers don't edit the Work list: a worker's result goes in its handoff response, and t... | Active |
| P19 | One integrator at a time, by lock: tools/integrator.py keeps the lock in git's common f... | Active |
| P20 | The integrator merges with tools/integrate.py <branch> --as <name>: merge, settle hando... | Active |
| P21 | Every place the viewport predicts what FreeCAD will compute (lengths today; circles, sp... | Active |
| P22 | Small fixes take P08's light path (nothing you'd notice, no protocol / format / boundar... | Active |
| P23 | The decision log is two files with the same IDs: docs/decision-log.md is what's live (a... | Active |
| P24 | Jobs run through a queue with two buttons: a worker takes a job (its own worktree, bran... | Active |
| P25 | A job's scratch files, logs and measurements go in scratch/ inside its worktree (ignore... | Active |
| P26 | Leftovers reach the integrator's list by themselves: a worker writes each one as its ow... | Active |
| P37 | A worker session does one job: take, work, done, then it stops and tells you it's ready... | Active |
| P38 | Workers are started in a visible Terminal window with Remote Control, so you can follow... | Active |
| P39 | The integrator has no timed check-ins: it is woken only by the queue, with job.py watch... | Active |
| P40 | A worker deals with its own hung processes; the integrator hears only of a worker that ... | Active |
| P41 | H059 includes the direct ID allocation sites in viewport/tools/, selection.gd and main.... | Active |
| P42 | A brief for a job that touches saving, reloading or the worker link has a 'What can fai... | Active |
| P43 | The integrator doesn't run a light /code-review on every merge; review stays as docs/in... | Active |
| P44 | A brief's rule says what it's for as well as what to do. | Active |
| P45 | Agents work in parallel by files, not topics, as P11 said (each job lists its Touches a... | Active |
| P46 | A worker may update, without asking first, a tools/test_*.py check outside its Touches ... | Active |
| P47 | A worker's question accepts follow-up answers until the worker reads the pending answers. | Active |
| P49 | Once integrator review and tests pass, merge and push without stopping to ask: the inte... | Active |
| P52 | The Gemini-integrator trial (P48) is closed: its work on main is kept, and the integrat... | Active |
| P53 | William's gate on work is choosing which Work list items become jobs; once a job's revi... | Active |
| P54 | The organization is the parent folder (01_Principles ... | Active |
| P56 | The code (viewport/, worker/, tools/, tests/, the .command files) moves into Napkin/05_... | Active |
| P57 | Each code base keeps its own job system (board, briefs, job tools, worktrees) since a j... | Active |
| P58 | Organization is its own git repo with a private GitHub remote the integrator pushes to;... | Active |
| P60 | Code base folders use the Organization's numbers, so a number means the same thing at b... | Active |
| P61 | The first move takes decision-log.md and decision-archive.md into Napkin/03_Past_Decisi... | Active |
| P62 | The Organization repo is named comitatus (private GitHub repo wweatherall/comitatus); t... | Active |
| P63 | Job worktrees live in Organization/08_Code_Bases/.worktrees/<code base>/<id> (hidden, o... | Active |
| P64 | The organization is named comitatus, and so is its folder: ~/Sites/comitatus (was ~/Sit... | Active |
| P65 | Work list items (T) and open questions (Q) become one file each too, like rulings (T146... | Active |
| P66 | Generated files in the comitatus repo (05_Jobs, 06_To-dos, the principles ranking) are ... | Active |
| P69 | The organization's tools live in comitatus/09_Tools (a code base's own stay in its tool... | Active |
| P70 | comitatus's principles (comitatus/01_Principles/principles.md) and the org chart (comit... | Active |
| P71 | Personal time: a coder whose job comes back clean (merged without being returned) may s... | Active |
| P73 | A worker doesn't ask the integrator before a change outside Touches that follows mechan... | Active |
| P74 | The hopper brings in the integrator only when all work is paused: nothing in progress a... | Active |
| P75 | The hopper's pace defaults to one at a time: a board without a Pace line, or with an unknown one, runs... | Active |
| P78 | The hopper routes each job by quota: an agent at or under its floor of quota left (5-ho... | Active |
| P79 | When a job stalls (the queue's deadline passes with no sign of life, most likely a perm... | Active |
| P80 | When a worker asks William a question and he isn't there to answer, the integrator answ... | Active |
| P84 | On William's word, the hopper watcher (or the integrator) can send a chosen job to a ch... | Active |
| P85 | The hopper has two quota floors per agent, one for the 5-hour window and one for the we... | Active |
| P86 | The hopper's animated picture has a colour for each agent: Claude orange; Codex (ChatGP... | Active |
| P87 | The hopper's animated picture also shows the integrator at its desk, moving while a mer... | Active |
| P88 | On William's word the hopper watcher (or the integrator) may send a job out now: SEND_A... | Active |
| P89 | Jobs ask for a size, not an agent: the integrator writes each brief's For: as large, me... | Active |
| P90 | No hand-written architecture map: ARCHITECTURE.md is deleted, with the Architecture: li... | Active |
| P91 | Where the records live: the decision log is 03_Past_Decisions/ (one file per ruling, Wo... | Active |
| P92 | A Work list item closes when its last job is written: that job's brief says Completes: ... | Active |
| P93 | Worker feedback goes to a hopper job, not a to-do: at 10 unread entries the hopper queu... | Active |
| P95 | A job's For: line is binding: a size (large, medium, small) and, optionally, a brand (c... | Active |
| P96 | Probes persist: a job that measures or trials something commits its scripts (and builde... | Active |
| P97 | The hopper starts an integrator only when no integrator is open: no claude process run ... | Active |
| P98 | A merge runs the tests covering the files it changes, plus the dense quick set; a chang... | Active |
| P99 | Heavy test processes share the machine's test lanes: at most TEST_LANES (6) run at once... | Active |
| P100 | William's drawings saved on main (.FCStd under 04_Napkin_Drawings, new or changed) are ... | Active |
| P102 | William's feedback bundles (H366) ride the worker-feedback digest (P93): each digest jo... | Active |
| P103 | Coders make behaviour choices themselves: take your best guess from the principles and ... | Active |
| P104 | Move from asking permission to asking forgiveness on scope: coders do more on their own. | Active |
| P105 | The integrator may review a job's Changed from the brief: and Behaviour choices: lines ... | Active |
| P106 | Any value William or the hopper watcher sets changes the programs' behaviour: a setting... | Active |
| P107 | William's feedback from the app always becomes work: a job for the integrator or a code... | Active |
| P108 | Worker feedback digests queue at 30 unread entries, not 10. | Active |
| P109 | Touches decides routing; briefs keep For: for history. | Active |
| P110 | The hopper starts one ChatGPT watcher through Codex. | Active |
| P111 | Bug fixes and investigations always count as large. | Active |
| P112 | Org-only Work items stay in the code base's Work list: the list belongs to the job queu... | Active |
| P113 | Tests outside the app (comitatus's engine tests, a code base's tools/ tests) are kept o... | Active |
| P114 | Coders cross files without asking (William, 2026-12-21: 'when you're crossing files, as... | Active |
| P115 | A coder on a bug job reproduces the bug on main before building anything. | Active |
| P116 | The deep save checks run in a daytime merge only when saving or undo code changed (the ... | Active |
| P117 | A complex feature gets two more jobs after it is built: a high-end model from a differe... | Active |
| P118 | By day a merge runs one small check for every bug we have met, plus the tests the job i... | Active |
| P119 | Every test runs on the Linux box, except the night run, which stays on William's Mac. | Active |

## Open questions

| # | Question | Status |
|---|---|---|
| Q1 | Add a third smoothing stage to remove the small acceleration corner at the moment FreeC... | Open |
| Q4 | Feel test on your own machine: wave duration, breathing speed, orbit smoothness. | Open |
| Q8 | Cut list for angled cuts (D02). | Parked |
| Q14 | B toggles 'New board', but in SketchUp B is Paint Bucket. | Open |
| Q21 | Revisit drawing generation (plans). | Parked |
| Q24 | Idea to explore: separating solids or 'exploding' parts. | Parked |
| Q32 | Delete / Backspace rules (I48): try them on real hardware and settle them. | Open |
| Q33 | Choose a keyboard shortcut for the Polygon tool (built without a hotkey first, toolbar ... | Open |
| Q35 | Extruding off a drawing on a board's face (refines I04b): William leans toward making t... | Open |

## Work list

| # | Item | Status |
|---|---|---|
| T9 | Reserve: answer from plain shapes first, let FreeCAD's feature tree catch up when idle. | Parked |
| T14 | Face ties (I26b): pushes and cuts made up to a face stay tied to it (FreeCAD expression... | Split |
| T17 | Stage 2 (Q19): watch the model file; reload FreeCAD's saves automatically with a wave; ... | Split |
| T18 | Stage 3 (Q17): open FreeCAD files Shop Sketch didn't make, adopting each solid as a boa... | Parked |
| T21 | Exploded view for assembly diagrams (Q24): a separate action, not a model change. | Parked |
| T22 | Drawing flow (Q21): a sheet per part; assembly overview; cut list + material totals; cu... | Parked |
| T25 | Redo the interface in AppKit: real macOS toolbar, controls, measurements field and pane... | Parked |
| T35 | Branch-safe IDs and action boundaries (U02): IDs that never collide across kept branche... | Split |
| T36 | Branching undo history (U01): keep abandoned futures; history panel on the right (~20 s... | Split |
| T37 | Merge branches (U03): explicit command, preview, independent edits first, conflicts fla... | Parked |
| T38 | Push to another piece's surface with a choice of which piece is cut (I34, Codex S17). | Parked |
| T59 | Face ties for cuts and pocket floors: a cut or pocket made up to a face stays tied to i... | Parked |
| T65 | When a FreeCAD save dropped Shop Sketch actions, ask: re-apply them on top, or keep Fre... | Parked |
| T69 | Typed corrections that don't rewrite kept versions (from T35). | Parked |
| T73 | History stage 4: naming branches, comparing them, navigation polish (from T36). | Parked |
| T84 | Polygons and rotated rectangles. | Parked |
| T99 | Choose the Paint Bucket's key (Q14): B is 'New board' today (I04b) but the Paint Bucket... | Parked |
| T111 | Preferences: a window for the user's settings; first, the default units a new model (or... | Parked |
| T118 | 3-Point Circle: draw a circle from three points on its edge (like FreeCAD's 3-point cir... | Parked |
| T133 | Polygon: scrolling the mouse wheel between the centre click and the radius click change... | Parked |
| T135 | Reorganize the organization and code-base folders (principles, habits, case law, person... | Parked |
| T137 | Decimal commas for European typing of measurements. | Parked |
| T152 | Thin the tests without losing coverage: research how others do it (coverage-guided test... | Parked |
| T153 | Generated tests: inputs made fresh each run (a random seed, printed so a failure can be... | Parked |
| T165 | User test for William, one day after the fit rulings are built (I76, I77): try fits und... | Open |
| T167 | William's notes from a session in Napkin (2026-11-28), as written: blue is select & 2D ... | Parked |
| T168 | Keep the array when one copy inside it is moved: a FreeCAD array that holds a per-copy ... | Parked |
| T177 | Path link arrays: let Napkin lay copies of a board along a drawn path, as a FreeCAD Dra... | Parked |
| T178 | Component history: a read-only list of the selected object's edits with a preview of ea... | Parked |
| T179 | Human names in the FreeCAD file: William goes through the objects and properties Napkin... | Open |
| T180 | Array properties: offset, span and number for a selected array, each calculated from th... | Parked |
| T252 | Follow Me: sweep a profile along a path, a later option after Fillet (William, 2026-12-06) | Parked |
| T253 | Shift-click selects everything between two picks (the shortest connected path of edges)... | Parked |
| T284 | Hardware feel test (Q4) check: macOS menu accelerator for Cmd+, may not open preference... | Open |
| T300 | Pen tool (later): click for a corner, click-drag for a smooth anchor with mirrored hand... | Parked |
| T303 | Big-model speed check: a 200-board micro-benchmark in tools/ so a data-model or sync jo... | Parked |
| T304 | FreeCAD source-build notes: build baseline and patched FreeCAD from the same path (or c... | Parked |
| T331 | Try what merged on 2026-12-11 in the app (rebuild with tools/BUILD_THE_APP.sh): grid sn... | Open |
| T332 | Worker board kinds (architecture review 2026-12-11, Part 1 item 3): keep each operation... | Open |
| T340 | Saving tells the truth and can't be blocked by the render (G09; from an outside review,... | In progress |
| T341 | One test selection for every runner (from an outside review, 2026-12-11). | In progress |
| T342 | Leaving a model is one path with one guarantee (G09; from an outside review, 2026-12-11). | In progress |
| T344 | Refresh the Mirror and Move recorded-suite references: H493, H494 and H495 each found b... | In progress |
| T357 | William's 2026-12-12 3D-print feedback (H518 digest), each to draft first (C13): (1) ex... | In progress |
| T375 | Preserve the selected Napkin history when a FreeCAD branch recording is retried after a... | Open |
| T376 | Review the remaining Napkin polish ideas from the hands-on board and pocket exercise | Open |
| T396 | Component list (William's bundle ~/Documents/Napkin/Feedback/2026-12-17 223530: 'boolea... | Open |
| T408 | your call: William draws a set of kitchen cabinets in plain Napkin and in Napkin Assemb... | Open |
| T410 | Napkin Assembly: the part files become the real model: each part a native FreeCAD file ... | Open |
| T411 | Record a merged Duet/GitHub PR in the coder stats as it lands (job_metrics.py record-pr... | Parked |
| T418 | Follow-ups from H639/H640 (FreeCAD edits as actions, branch on FreeCAD save): breaking-... | Open |
| T419 | Follow-ups from PRs #19 and #22: drafts.gd _moved_bounds reads pres.body_tris[id] after... | Open |
| T445 | your call: pick a guide look. | Open |
| T474 | Copying a piece pulled off a loose linked copy drops its LinkTransform (worker/move.py ... | Open |
| T490 | Think through how snapping should work as a whole, once the door can be built (William,... | Open |
| T531 | Grid on cones and spheres (H627's proposal options 3-4) | Open |
| T540 | Stopped cuts end in a sloped or curved run-out as a router bit leaves, as an option (H7... | Open |
| T545 | Rotate's copy of a whole board inside a row: one new board, as Move's copy makes (I136)... | Open |
| T550 | Small likely bugs from the simplification survey: profile cuts on rows, snaps behind th... | Parked |
| T552 | Simplification refactors from the survey: unused code, Fillet and Chamfer as one operat... | Parked |
| T553 | After the door: one way to convert a row | Parked |
| T563 | Explore with William: link any size of one part to any size of another through a formul... | Open |
| T568 | Say so when a board lies almost wholly inside another one | Open |
| T569 | Left-hand keys: tools under the left hand, WASD to fly the camera, and the keys shown o... | Open |
| T570 | Panels fitted to their frame: a panel resizes with the door it belongs to | Parked |
| T601 | What the cloud review of saving, undo and links found (25 Dec): FreeCAD's changes merge... | Open |
| T602 | The merge test worth its minutes: the smallest set of tests that catches 80 to 90% of t... | Parked |
| T605 | Sphere: its own button beside Circle, built as a spun half circle so Revolve can follow... | Open |
| T606 | Scale: make things bigger or smaller, evenly or along one axis; holes and roundings kee... | Open |
| T607 | Revolve: pick a drawing, put a dotted centre line across it and spin one side, joining ... | Open |
| T614 | Pulling a hole's floor up joins it while the chip says Separate piece (the stacking toy... | On the board (H928) |
| T632 | What the workers asked for: a new action's missing places, and tests that run the right... | Open |
| T636 | One shared set of steps for the drawing tools: first click, follow, type a size, retype... | Open |
| T646 | Your feedback from both computers lands in one place by itself (William, 2026-12-27) | Open |
| T647 | The hopper, its watcher, the integrator and the night run move to the Linux box (Willia... | Open |
| T650 | While placing a hole, show and type its distances from the two nearest edges, and chang... | Parked |
| T659 | A copy in Move snaps to the board it was copied from, so stairs can be pointed (William... | Open |
| T664 | Our tools: start the job that was asked for, let a returned job be retaken, and list ev... | Open |
| T671 | Speak a feedback note instead of typing it: the feedback window records and this comput... | Open |
| T672 | A debug mode for the tutorial: go between levels, talk while showing views, build level... | On the board (H924, H925) |
| T674 | Fewer tools on a phone: the ones the tutorial uses, and the rest behind More (William, ... | On the board (H927) |
| T675 | Union, cuts and drawings that failed while William made a printed part (William's notes... | On the board (H930) |
| T676 | Fillets and chamfers that refused, and the wrong reason they gave (William's notes, 202... | On the board (H931) |
| T677 | Add and remove edges and faces of a fillet or chamfer after it's made (William's notes,... | On the board (H932) |
| T678 | Guides and snaps that missed or went another way (William's notes, 2026-12-29) | On the board (H933) |
| T679 | A typed minus that didn't go back, a push that switched direction, and measurements wit... | On the board (H934) |
| T680 | ⌘S names the file, a print says where it is, and panels don't overlap (William's notes,... | On the board (H935) |
| T681 | Undo and redo under the left hand (William's notes, 2026-12-29) | On the board (H936) |

## Tunables

<!-- Tunables generated by 09_Tools/engine/tunables.py -->
Generated from the definitions. Change the setting in the place named in **Change it in**, or edit its description and decision in the source marker.

| Setting | Value | What it does | File | Decision | Change it in |
|---|---|---|---|---|---|
| AMP_COMP | `1.11` | Widens the breathing aim so the smoothed front spans BREATH_LO to HOLD. | viewport/waves.gd | W09 | Code |
| ARC_TANGENT_PT | `28.0` | How far, on screen in points, an arc's tangent end and tangent bulge at a corner (and the same-as-last start) catch the cursor. | viewport/preferences.gd | I88 | Preferences |
| AXIS_GAP_FRAC | `0.15` | Width of each negative-axis gap as a fraction of its grid step. Zero draws solid axes. | viewport/preferences.gd | T327 | Preferences |
| AXIS_LINE_PX | `1.75` | Width of the red/green/blue axes when Bright, in points. | viewport/grid.gd | W12 | Code |
| BREATH_LO | `0.3` | Bottom of the breathing range. | viewport/waves.gd | W07 | Code |
| BREATH_W | `2.4` | Breathing speed in radians per second. | viewport/waves.gd | W07 | Code |
| cell_size | `0.016` | Size of the pigment cells, in metres. | viewport/waves.gd | W03 | Code |
| CLOSE_WAIT_S | `10.0` | Closing a window waits this long (seconds) for FreeCAD to save the latest revision before asking Retry / Close without saving / Cancel. | viewport/save_prompts.gd | I55 | Code |
| common.EDGE_SIDES | `20` | the fewest sides a drawn circle has, however small; FreeCAD's mesh has 126 | worker/common.py | H880 | Code |
| common.MESH_SAG | `0.1` | mm the window's mesh may lie inside a curved face, at the finest | worker/common.py | H855 | Code |
| common.MESH_SAG_MAX | `0.5` | mm the same, at the coarsest: a ball over 0.75 m | worker/common.py | H855; selection_view.gd COARSE_TOL | Code |
| common.MESH_SAG_SHARE | `1 / 3000` | the sag as a share of the face's width between the two | worker/common.py | H855 | Code |
| CURVED_GRID_FROM | `"middle"` | where s is counted from on an open curved face: "middle" (the middle of the curve, T401) or "edge" | viewport/inference.gd | the worker's frame start | Code |
| DAY_EXTRA_S | `30` | seconds of recorded test time a day run may add for the actions a change touches; the rest waits for the night. | tools/test_scope.py | P118 | Code |
| draft_alpha | `0.55` | Opacity of draft (unconfirmed) boards. | viewport/main.gd | W05 | Code |
| DRAG_PT | `6.0` | Rectangle, Push/Pull, Move: the cursor moving this far (points) with the button down makes it a drag (ends on release). | viewport/preferences.gd | I43 | Preferences |
| DRAWING_GRID_ALPHA | `0.95` | how strong that grid's grey is, 0 to 1. | viewport/grid.gd | T621 | Code |
| DRAWING_GRID_DARKER | `0.15` | how much darker than the ground grid it is, so it shows in mid-air over it, 0 to 1. | viewport/grid.gd | T621 | Code |
| DRAWING_GRID_PX | `100.0` | how far past the shape and the pointer the grid on the drawing's plane reaches, in screen pixels | viewport/grid.gd | T621 | Code |
| EDGE_PT | `8.0` | Line/grid snap radius on screen, points. | viewport/preferences.gd | I18 | Preferences |
| EDGE_TAPER | `Vector3(0.5, 1.0, 6.0)` | Board edges' width at far distance, as a fraction of full width; near and far in metres from the camera | viewport/presenter.gd | T395 | Code |
| FADE_S | `0.08` | Seconds a hover takes to fade once the pointer has left. | viewport/light.gd | T578 | Code |
| FIT_PAUSE_DEG | `2.0` | Degrees within 90 where a fit to a rotating rectangular target pauses instead of jumping to the opposite face | worker/plane_fit.py | I76 | Code |
| FLY_SPEED | `0.8` | Camera flying speed with WASD as a fraction of camera distance per second. | viewport/preferences.gd | T569 | Preferences |
| GRID | `10.0` | Grid snap step in millimetres. Its built-in value follows the displayed grid. | viewport/preferences.gd | I03, I03b | Preferences |
| Grid fade | `Vector2(dist * 1.5 + 0.5, dist * 3.5 + 1.5)` | Where the grid starts and finishes fading out. | viewport/camera_rig.gd | W12 | Code |
| GRID_CATCH | `1.0 / 3.0` | How close, as a fraction of the grid step, a point must be to a grid line to snap to it. | viewport/inference.gd | T393 | Code |
| GRID_LINE_PX | `1.0` | Width of grid lines, in points. | viewport/grid.gd | W12 | Code |
| GUIDE_POINT_PX | `6.0` | A guide point's cross reaches this many screen pixels each way at any zoom. | viewport/guides.gd | H655 | Code |
| HOLD | `0.6` | Top of the breathing range (fraction of the wave's travel). | viewport/waves.gd | W07 | Code |
| HOLD_MS | `300` | Rectangle, Push/Pull, Move: a press held this long also counts as a drag. | viewport/preferences.gd | I43 | Preferences |
| HOVER_S | `0.14` | Seconds the hover light takes to spread across what's under the pointer. | viewport/light.gd | T578 | Code |
| IDLE_SAVE_S | `0.25` | Seconds of quiet before the worker autosaves. | worker/serve.py | A24 | `SERVE_IDLE_SAVE_S` environment variable |
| INFER_DEG | `8.0` | Drag within this many degrees of an axis's on-screen direction to stick to it. | viewport/preferences.gd | I18 | Preferences |
| KINDLE_S | `0.05` | Seconds a hover takes to reach its strength; a pointer passing over leaves hardly a trace. | viewport/light.gd | T578 | Code |
| LEAD | `0.10` | Seconds of look-ahead; cancels overshoot from the smoothing. | viewport/waves.gd | W09 | Code |
| left_hand.keys | `false` | Left-hand keys: tools under the left hand, WASD to fly the camera. | viewport/preferences.gd | T569 | Preferences |
| left_hand.overlay | `"full"` | The keys over the view: Full, Faint (a quiet outline in the same places; a key you press, a locked axis and the copy count show at full strength) or Off. | viewport/preferences.gd | T569, H800 | Preferences |
| LINE_PX | `1.5` | Width of board edges, outlines and previews, in points (doubled on a Retina screen). | viewport/presenter.gd | W12 | Code |
| LOCK_TINT | `0.55` | how much of the axis's colour a locked plane's grid takes on, 0 to 1. | viewport/grid.gd | T621 | Code |
| MISMATCH_TOLERANCE_MM | `0.01` | Maximum difference in each board bounding box coordinate or typed length before the viewport records a mismatch. | viewport/mismatch_log.gd | T227 | Code |
| OUTSIDE_SAVE_WAIT | `10.0` | Seconds pending actions have to land after a save in FreeCAD before Napkin takes FreeCAD's version and moves its own actions to a branch of the history. | viewport/save_prompts.gd | A36, H640 | Code |
| OVERLAY_BIAS | `0.001` | How far highlights, drafts and lines are pulled toward the camera, as a fraction of their distance (invisible; beats flicker). | viewport/main.gd | W11, W12 | Code |
| pigment_strength | `0.4` | Darkness of the pigment cells. | viewport/waves.gd | W03 | Code |
| PROJECT_SAVE_S | `5` | Seconds of quiet before an Assembly project writes its part files and Assembly after saving its model. | worker/serve.py | A64, H815 | `SERVE_PROJECT_SAVE_S` environment variable |
| PULL_S | `0.18` | Seconds amber takes to rise from the footprint to the pulled face. | viewport/light.gd | T578 | Code |
| QUIET_AXIS_PX | `1.0` | Width of the axes when Quiet, in points. | viewport/grid.gd | T577 | Code |
| REJECT_DUR | `0.6` | Seconds for the red rejection wave. | viewport/waves.gd | W06 | Code |
| RELEASE_DEG | `12.0` | Angle at which an inferred axis lets go (bigger than INFER_DEG so it doesn't flicker). | viewport/preferences.gd | I18 | Preferences |
| REVEAL_ALPHA | `0.22` | how much of a board stays seen while a gesture shows what's behind it | viewport/presenter.gd | T378 | Code |
| RIM_PT | `2.0` | Width of the lit outline round the face a pull moves, in points. | viewport/tool_context.gd | T578 | Code |
| save_check.BOX_TOLERANCE_MM | `1e-3` | a reopened object's bounding-box corner moving further than this counts as a change | worker/save_check.py | G09, T228 | Code |
| save_check.VOLUME_TOLERANCE | `1e-6` | a reopened object's volume differing by more than this counts as a change | worker/save_check.py | G09, T228 | Code |
| SAVE_CHECK_MAX_S | `600.0` | Maximum seconds a background save check can run. | worker/serve.py | T228, H281 | Code |
| SELECT_S | `0.10` | Seconds a selection takes to deepen from the click. | viewport/light.gd | T578 | Code |
| SERVE_IDLE_EXIT | `0` | Seconds to stay alive after the last client leaves. Zero disables the timer. | worker/serve.py | W13 | `SERVE_IDLE_EXIT` environment variable |
| SERVE_MAX_UNSAVED_S | `5` | longest a model's unsaved work waits for a quiet moment across all windows before the worker saves it anyway | worker/serve.py | G09, H513 | `SERVE_MAX_UNSAVED_S` environment variable |
| SERVE_SAVE_CHECK_IDLE_S | `20` | how long nobody has sent anything before the newest save is reopened and checked | worker/serve.py | G09, T228 | `SERVE_SAVE_CHECK_IDLE_S` environment variable |
| SERVE_SAVE_CHECK_LOAD | `0.5` | the 1-minute load average must be below this fraction of the cores for a save check to start | worker/serve.py | G09, T228 | `SERVE_SAVE_CHECK_LOAD` environment variable |
| SLOW | `0.35` | How far before the hold the front starts slowing (longer = gentler arrival). | viewport/waves.gd | W09 | Code |
| SNAP_MARKER_PX | `10.0` | Screen-pixel diameter of the snap marker dot/box at all zoom levels | viewport/presenter.gd | G03,I85 | Code |
| SNAP_PT | `14.0` | Point snap radius on screen, points. | viewport/preferences.gd | I03 | Preferences |
| softness | `0.05` | Width of the blurred colour front, in metres. | viewport/waves.gd | W03 | Code |
| STATE_CACHE_MAX | `40` | Confirmed model states the viewport remembers for instant undo. | viewport/board_view.gd | A28 | Code |
| SURFACE_GRID_PX | `130.0` | how far from the cursor the surface grid reaches, in screen pixels | viewport/grid.gd | H526 | Code |
| TAU | `0.12` | Seconds per smoothing stage while waiting. | viewport/waves.gd | W09 | Code |
| TAU_UP | `0.20` | Seconds per smoothing stage when speeding back up after FreeCAD accepts. | viewport/waves.gd | W09 | Code |
| TEST_LANES | `6` | Maximum heavy test processes at once. Zero disables the shared limit. | tools/lanes.py | P99 | `TEST_LANES` environment variable |
| TIE_CRUMBLE_MS | `450` | Milliseconds the tie crumbles when removed. | viewport/preferences.gd | I86 | Preferences |
| TIE_LOCK_MS | `280` | Milliseconds the tie gesture holds before locking. | viewport/preferences.gd | I86, H343 | Preferences |
| ties.between_faces | `true` | A board drawn from one board's face to a facing board's face is tied to both: it stretches when either moves. | viewport/preferences.gd | I125 | Preferences |
| ties.copies_tie | `true` | A copy made unique from a tied board keeps its ties. | viewport/preferences.gd | I125 | Preferences |
| ties.corner | `true` | A board whose corner is snapped to another board's corner follows the faces that meet there. | viewport/preferences.gd | I125 | Preferences |
| ties.drawn_on_face | `true` | A separate piece drawn on a face is linked to it and follows it. | viewport/preferences.gd | I125, A61 | Preferences |
| ties.move_preview_chains | `false` | Move's preview of a board others are tied to: off, the tied boards ride along (as FreeCAD then moves them); on, only the moved board moves, the tied ones stay with teal chains to it and a faint outline of where they'll end up. The result is the same. | viewport/preferences.gd | I126 | Preferences |
| ties.move_snap_ties | `true` | Moves stay tied to the face they snap to: a board moved flat onto another's face (or corner to corner) follows it; Untie on the right-click menu. | viewport/preferences.gd | I125, T523 | Preferences |
| ties.move_unties | `true` | Moving a tied board off its face unties that end; off, such a move is refused. | viewport/preferences.gd | I125 | Preferences |
| ties.property_edit_unties | `true` | Editing a tied size (Properties, Push/Pull) unties that end; off, the end goes back to its face. | viewport/preferences.gd | I125 | Preferences |
| ties.show_chains | `"board"` | Which boards show their ties as teal chains: the ones selected or under the pointer, every board, or none. A tie that breaks still crumbles in red. | viewport/preferences.gd | I86, H793 | Preferences |
| ties.trim_follows_cutter | `true` | A Trim's cut follows its cutter when the cutter moves or changes. | viewport/preferences.gd | I125, I95 | Preferences |
| TOOLBAR_ICON_PT | `30` | Toolbar icon size in points; the icons are redrawn and the bars grow at once when preferences.json changes. | viewport/preferences.gd | I96, H327 | Preferences |
| TRACKPAD_PX | `33.0` | Trackpad speed during orbit and pan. | viewport/preferences.gd | I22 | Preferences |
| trim.panel_seconds | `8.0` | After Trim cuts clicked boards, how long its Cutter / Loses material panel stays up for changes (counted while the pointer is off it) before it fades. | viewport/preferences.gd | I128, I129 | Preferences |
| Undone steps height | `90.0` | px; more of them than fit in this scroll | viewport/property_panel.gd | H880 | Code |
| units.default | `null` | Default display units for new models. | viewport/preferences.gd | I63 | Preferences |
| units.hyphens | `"first"` | What a hyphen before a fraction means (1-3/4"): set by the first measure typed in a model that shows a style (1-3/4 joins, 1 3/4 subtracts), or always the one way. Units has the switch for a model. | viewport/preferences.gd | I143 | Preferences |
| units.spaced_hyphens | `"subtract"` | With spaces round it (24 - 1/2), where hyphens join: it subtracts, or joins too. | viewport/preferences.gd | I143 | Preferences |
| view.axes | `"quiet"` | The red, green and blue axes through the model: Quiet (thin and dusty) or Bright. Locks, guides and snaps along an axis are bright either way. | viewport/preferences.gd | T577 | Preferences |
| view.closed_curves | `"smooth"` | A Curve closed on its start: one smooth loop all the way round (it is pulled by its control points, so it doesn't pass through them), or the curve through them with a corner where it began. Curves already drawn don't change. | viewport/preferences.gd | H807 | Preferences |
| view.cylinder_grid | `"even"` | The grid round a whole cylinder: even steps, as many half way round as its diameter has on the ground grid, or the normal step measured on the wood. | viewport/preferences.gd | H805 | Preferences |
| view.double_click_face | `"drawing"` | A double-click on a face inside a board: opens the drawing that face was made from (a hole or a rounding shows its size, ready to type), or picks the faces round it and then the whole board. | viewport/preferences.gd | H864 | Preferences |
| view.drawing_grid | `true` | A faint grid on the plane you're drawing on, when it isn't the ground, from the first click until the shape is done; a plane locked with an arrow is that grid with a hint of its axis's colour. Off, a locked plane is strong lines. | viewport/preferences.gd | T621 | Preferences |
| view.face_the_drawing | `false` | Opening a step's drawing turns the view to look straight at it; off, the view stays where it is. | viewport/preferences.gd | H864 | Preferences |
| view.frame_rate | `false` | Frames a second and the slowest frame of the last second, in the status bar; "idle" when nothing is being drawn. | viewport/preferences.gd | H803 | Preferences |
| view.highlights | `"animated"` | Animated: the light of a hover spreads from the pointer, a selection deepens from the click, and a pull's amber rises with it. Instant: the same colours at once, as also when the Mac's Reduce motion is on. | viewport/preferences.gd | T578 | Preferences |
| view.scale_features | `false` | Scale holes and roundings as well: off, a hole, a cut, a fillet and what sticks out (a tenon) keep their size and their distance from the nearer end; on, everything scales with the board. | viewport/preferences.gd | H846 | Preferences |
| view.shading | `"carved"` | Carved: bevels, chamfers and mouldings are toned by which way they slope, so they read without their lines. Plain: every face nearly the same white. | viewport/preferences.gd | T577 | Preferences |
| view.sphere_on_surface | `true` | Sphere sits on the surface (the click is the bottom, lifted by its radius); off, the click is its centre so it sits half below. | viewport/preferences.gd | H845 | Preferences |
| WATCH_S | `0.25` | How often the worker looks at each open model's file for a FreeCAD save (one stat per model); a change must hold still for one look. | worker/serve.py | A36 | `SERVE_WATCH_S` environment variable |
| Wave duration | `clampf(reach / 0.7, 0.5, 1.0)` | How long the front takes to cross a board. | viewport/waves.gd | W01 | Code |
| WORKER_MAX_RESTARTS | `5` | Worker restarts allowed in a minute before Napkin gives up and says so. | viewport/worker_process.gd | A27 | Code |
| Zoom to fit margin | `1.1` | Zoom to fit leaves this much room round what it frames (1 = touching the edges). | viewport/camera_rig.gd | H787 | Code |
| ZOOM_MAX_STEPS | `3.0` | One scroll event never zooms more than this many notches. | viewport/camera_rig.gd | I30 | Code |
| ZOOM_STEP | `0.88` | Zoom per notch of a mouse wheel. Smooth-scrolling mice add up to the same per notch. | viewport/preferences.gd | I30 | Preferences |

## Details
