## Causes found

| H542 said | pairs read | coder | brief | william | inherited | nearby | feature | unclear |
|---|---|---|---|---|---|---|---|---|
| (a) | 65 | 13 | 5 | 6 | 16 | 6 | 18 | 1 |
| (b) | 15 | 0 | 1 | 1 | 4 | 2 | 7 | 0 |
| (c) | 30 | 0 | 0 | 20 | 0 | 0 | 10 | 0 |
| (a+b+c) | 110 | 13 | 6 | 27 | 20 | 8 | 35 | 1 |
| (d), random 40 | 40 | 0 | 0 | 1 | 1 | 0 | 38 | 0 |

### Per model of the originating job

| | code jobs | added lines | H542: jobs with a (a) | H542: (a) pairs / 1k L | H542: jobs with (b) | origins: coder | brief | william | jobs with a counted fault | counted / job | counted / 1k L | coder / 1k L |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| opus | 25 | 6669 | 12 (48%) | 2.40 | 0 (0%) | 4 | 1 | 3 | 6 (24%) | 0.32 | 1.20 | 0.60 |
| sonnet | 103 | 11949 | 11 (11%) | 1.00 | 2 (2%) | 2 | 2 | 4 | 8 (8%) | 0.08 | 0.67 | 0.17 |
| sol | 59 | 14424 | 7 (12%) | 0.69 | 6 (10%) | 3 | 1 | 6 | 9 (15%) | 0.17 | 0.69 | 0.21 |
| astra | 2 | 204 | 0 (0%) | 0.00 | 0 (0%) | 0 | 0 | 0 | 0 (0%) | 0.00 | 0.00 | 0.00 |
| hydrogen | 68 | 11306 | 13 (19%) | 1.50 | 2 (3%) | 5 | 3 | 12 | 12 (18%) | 0.29 | 1.77 | 0.44 |
| neon | 16 | 8059 | 6 (38%) | 1.12 | 2 (12%) | 4 | 0 | 1 | 2 (12%) | 0.31 | 0.62 | 0.50 |
| codex-auto-review | 1 | 504 | 1 (100%) | 3.97 | 0 (0%) | 0 | 0 | 1 | 1 (100%) | 1.00 | 1.98 | 0.00 |

### Per `For:` size of the originating job

| | code jobs | added lines | H542: jobs with a (a) | H542: (a) pairs / 1k L | H542: jobs with (b) | origins: coder | brief | william | jobs with a counted fault | counted / job | counted / 1k L | coder / 1k L |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| small | 71 | 4651 | 5 (7%) | 1.08 | 0 (0%) | 1 | 0 | 4 | 4 (6%) | 0.07 | 1.08 | 0.22 |
| medium | 83 | 12950 | 16 (19%) | 1.47 | 2 (2%) | 7 | 3 | 6 | 13 (16%) | 0.19 | 1.24 | 0.54 |
| large | 51 | 20809 | 19 (37%) | 1.30 | 4 (8%) | 9 | 1 | 5 | 10 (20%) | 0.29 | 0.72 | 0.43 |
| pre-P89 | 71 | 15236 | 11 (15%) | 1.05 | 6 (8%) | 2 | 3 | 12 | 12 (17%) | 0.24 | 1.12 | 0.13 |

### Pre-H200 and external origins (listed, not counted above)

| pairs | origin | origin_cause | fault |
|---|---|---|---|
| 1, 21, 69, 72, 73 | before H200 | coder | H051/f0661615 Geo.arr3 rounded unit normals to 0.001 |
| 8 | before H200 | coder | H055 (2c91ed7f) waiting_handoffs ASK/ANSWERED regex matched false positives |
| 12 | external | external | Godot trimesh intersect_ray with hit_back_faces=true returns far face |
| 13 | before H200 | william | T53/H015-H019 added fit without stretch draft; William requested I101 in H369 |
| 25, 52 | before H200 | coder | H199 (d5c17e84) DEFAULT_PATHS pointed at William's real model paths |
| 26 | before H200 | brief | H173 (e4efcc9e2) checked undo_floor > 0 before stage-3 adopted files (floor 0) existed |
| 27 | before H200 | coder | T42 (d39a7f58) export checked isinstance(e.Curve, Part.Line), missing corner curves |
| 51 | external | external | Godot Float32 Vector3 single-precision arc endpoints vs FreeCAD TOL |
| 71 | before H200 | coder | H085 (5212f66d3) / line_tool used tight 0.001 mm plane check against Float32 hits |
| 89, 98 | before H200 | brief | T8 (8999dabb) added switch_model before close-path save guarantees existed |
| 97 | before H200 | coder | H173 (e4efcc9e2) moved journal inside .FCStd (A44) without updating H048's 'beside the file' text |
| 114 (d) | external | external | OCCT untessellated BoundBox is loose on curved fillet faces (used since H063) |

### Same family

52 of the 150 pairs read have a source coded by Opus or Sonnet (same family as me); 14 of those are counted causes (coder, brief or william).

### For William to spot-check

Same-family source (Opus or Sonnet coded), 10 counted and 5 not, chosen at random (seed 550):

- pair 24: H249 -> H530 (`git show 8432fa5a1c`): I read **william**: I106 (William: 'why not use the same model file?') supersedes H249's throwaway-copy plan pages
- pair 32: H281 -> H325 (`git show d924086dfa`): I read **brief**: summarize() compared BoundBox as briefed; FreeCAD's cached tessellation shrinks curved boxes, which the brief did not warn of
- pair 39: H285 -> H441 (`git show 5d6f4e3071`): I read **william**: H441 cites William 2026-12-10 'should not the whole board with all its edits be rotated?'; H285 edited the first sketch's spin as its brief said
- pair 49: H310 -> small-fixes:4df1989 (`git show 4df1989ccc`): I read **coder**: H310's edge match tested Curve.TypeId == Part::GeomLine, so FreeCAD's unnamed corner curves were mistaken; the three-roundings corner is a case a fillet test should have had
- pair 67: H354 -> H506 (`git show 5001c08843`): I read **william**: A61 William 2026-12-12 replaces the A53 join default; menu order swapped
- pair 85: H412 -> H417 (`git show 501905b0fd`): I read **coder**: H412's add_to_touches wrote reasons with a slash (undo/redo) that touches_problems rejects
- pair 93: H451 -> H505 (`git show fee5fd302c`): I read **william**: H505 quotes William's markup circling the line; H451 built the line as William's own idea 'let's try it and see'
- pair 96: H474 -> H476 (`git show 40f714161f`): I read **coder**: H476 digest item: running_note named the runner around the test; H474's brief said the hung test is 'named'
- pair 99: H483 -> H529 (`git show 44d573833b`): I read **brief**: H483 copied the job into rec['built'] as briefed; closing windows (H207's job) was not in its brief, and the copy omitted 'windows'
- pair 101: H487 -> H505 (`git show fee5fd302c`): I read **william**: H505 quotes William; grid.gd shader replaced by seven-spacing fades
- pair 27: H266 -> small-fixes:4df1989 (`git show 4df1989ccc`): I read **inherited**: isinstance(e.Curve, Part.Line) read FreeCAD's unnamed corner curves as curved; export check older than H266's work
- pair 63: H337 -> H516 (`git show c5475922fa`): I read **inherited**: H516 brief: 'All were there before the migration'; H337's code was a verbatim move
- pair 88: H431 -> H441 (`git show 5d6f4e3071`): I read **feature**: PROTOCOL_VERSION bump 59 -> 60, mechanical
- pair 133: H293 -> H378 (`git show f442e0f046`): I read **feature**: H378 adds the Group button's action list (new behaviour)
- pair 144: H354 -> H372 (`git show 52894b4378`): I read **feature**: H372 new behaviour: Tab step (tilt plane) in Rectangle

Other source models, 15 chosen at random:

- pair 1: H201 -> H473 (`git show bd60cde89a`): I read **inherited**: H473 brief: Geo.arr3 rounding was the shared helper every tool used; H201 sent the normal the way all tools did
- pair 10: H209 -> H439 (`git show 5dd2df9ca9`): I read **feature**: tooltip wording changed because H439 changed what grid snap does
- pair 11: H211 -> H233 (`git show 0f33e516cc`): I read **william**: H233 request quotes William 2026-11-28 'only complete circles/polygons work'; refactor of register_line carried it
- pair 12: H211 -> H344 (`git show b0cad82973`): I read **inherited**: H344: Godot trimesh back-face hits; the ray query is older than H211's changes
- pair 15: H217 -> small-fixes:58c58b5 (`git show 58c58b53f2`): I read **brief**: H217 ensure_clean raised on a dirty lane as designed; a test writing a checked-in file was not foreseen
- pair 35: H284 -> H297 (`git show 4334ea2e56`): I read **feature**: selection.gd gains mirror-group maps; new behaviour of H297 (A51)
- pair 50: H311 -> H340 (`git show 0eeb577949`): I read **feature**: H340 consolidation again (24 lines of is_pd_body etc. to ref.is_station)
- pair 53: H317 -> H330 (`git show f0bd4690f3`): I read **coder**: H317 built the single-board LinearPattern row and its tip read gave the whole pattern; H330 brief: 'H317 built it'
- pair 77: H393 -> H401 (`git show 47ea036bf6`): I read **feature**: later diff gives fillet edge rows names ('top front edge'), new behaviour
- pair 78: H394 -> H516 (`git show c5475922fa`): I read **feature**: H516 renames accessors (inside_target -> feature_target, before_pattern -> is_pattern_station); mechanical
- pair 82: H398 -> H505 (`git show fee5fd302c`): I read **william**: H505 'William's words' on zoom; H398 was briefed as 'an attempt, can be adjusted later'
- pair 114: H317 -> H331 (`git show 874ba4c6dd`): I read **inherited**: H331: OCCT's untessellated BoundBox is loose on curved faces; BoundBox use predates H317's tip read
- pair 117: H232 -> H491 (`git show b47f98c173`): I read **feature**: H491 planned refactor: pres.drafts -> pres.draft_layer.drafts
- pair 123: H204 -> H340 (`git show 0eeb577949`): I read **feature**: H340 planned consolidation moved ArrayMember into board_kinds
- pair 131: H371 -> H456 (`git show edd6a50355`): I read **feature**: H456 planned refactor: Rotate drafts from the action

