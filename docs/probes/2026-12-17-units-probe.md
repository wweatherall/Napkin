# Units probe, 2026-12-17

William (voice, 2026-12-17 16:50Z): units should be part of how Napkin understands a value, at the contract level.
A value knows whether it is a plain number, a length (one dimension), an area (two) or a volume (three), and "it will
fail if it doesn't". He sketched it as classes (a measurement, inherited by line, area and volume, each with a degree
trait). This probe maps where measured values flow, proposes one type, and builds a working prototype with tests.
Nothing here changes saved files or what the window sends today.

## Recommendation: one Quantity type with a dimension exponent

A `Quantity` is a number plus its dimension: how many times length (and angle) are multiplied into it. A plain number
is (0, 0), a length (1, 0), an area (2, 0), a volume (3, 0), an angle (0, 1). The kinds William named are just names
for those exponents, so the code still says "length" and "area" everywhere.

Why not a class per kind (Line, Area, Volume inheriting from Measurement):
- Arithmetic decides the kind. Length × length is an area, area ÷ length a length, length ÷ length a plain number.
  With classes, every pair needs its own rule (a 4 × 4 multiplication table, then division); with an exponent the
  rule is one line: add the powers.
- Intermediate values need a kind too. `B.Length * B.Width / B.Height` passes through mm² on its way to mm. Classes
  can't name mm⁴ or mm⁻¹ without inventing more classes; an exponent just says "a value in mm⁴".
- It is what FreeCAD already does (`Base.Unit.Signature` holds the same exponents, plus mass, time and the rest) and
  what `viewport/units.gd` already did inside its evaluator ([value, length power]). Napkin reads FreeCAD's answer
  straight into it.
- The degree trait William described is the exponent. Inheritance would add a type hierarchy without adding a check.

## Where measured values flow (the map)

| Place | What it carries | Before the probe |
| --- | --- | --- |
| Op contracts (`worker/*.py CONTRACTS`, `op_contracts.py`) | every op field | numeric fields were all "number": a length, an angle (`rotate.angle`, `hole.cut_angle`) and a count looked the same |
| Window → worker ops (`docs/protocol.md`, `requests.gd`) | bare numbers in mm and degrees | no kind on the wire |
| Pull / Move typed values (`measure_box.gd`) | `Units.evaluate_length` | already declined anything that isn't a length, then asked FreeCAD, which refused with "The result must be a finite length" |
| Typed length entry (`worker/length_input.py`) | FreeCAD's evaluator | checked `q.Unit` is a length, message didn't say what came instead |
| Properties cells, value mode (`object_properties.py`) | FreeCAD evaluator | length rows checked; number and angle rows checked against "wrong units" |
| **Properties cells, expression mode** | `setExpression` | **no check at all** (see below) |
| Linked shares (T345, PR #10) | a plain-number factor | a "finite number"; becomes a number-kind field once #10 merges |
| Tape measure (branch on #10) | a length | a length; the cell it fills checks the row's kind |

**What FreeCAD does on its own (1.1.3, checked here):** it does not check units on expressions. `C.Length =
B.Length * B.Width` stores "100 mm^2" in a Length property and the model recomputes as if it were 100 mm;
`Placement.Base.x` takes an area as 100 mm; `B.Length / B.Width` shows "1 mm^2"; Height takes "10 deg". Napkin's
Properties expression mode handed the text straight to `setExpression`, so an area could land in a length cell with
no error. This was the one real hole the map found, and the prototype closes it.

## What the prototype does

- **`worker/quantity.py`** and **`viewport/quantity.gd`**: the type, twins of each other. `+`, `-` and comparisons
  refuse mixed kinds ("Can't add a length (mm) and an area (mm²)"); `*` and `/` combine the powers; `require(kind)`
  refuses with "That's an area (mm²), and a pull needs a length (mm)". Only a bare 0 counts as any kind for + and -
  (a running total starts at 0). The window's version carries its refusal in `.error` instead of raising, so a
  refused value stays refused through later steps.
- **Every numeric op field names its kind** with `"unit"` (number, length, area, volume, angle). A chamfer's `size2`
  is an angle when its `kind` is "angle" (`unit_when`). Points and displacements are lengths. A test fails if a new
  numeric field forgets its unit.
- **A typed value on the wire**: `{"q": 150, "unit": "length"}`. A bare number is read as the field's declared kind,
  so every saved journal and every op the window sends today means what it meant. A tag of the wrong kind is refused
  ("circle: radius is an area (mm²), and it needs a length (mm)"); a tag of the right kind is unwrapped to the bare
  number in `Session.sync` before the journal and the sync prefix see it. A tag where no unit goes is refused.
  A board step's sub-ops are checked with the outer op.
- **Properties expressions** are evaluated first and refused when their answer is the wrong kind for the row. An
  expression FreeCAD can't evaluate yet, or whose answer isn't a number, is left to FreeCAD as before.
- **Typed length entry** names what came: "That's an area (mm²), and a length entry needs a length (mm)".

## Checks on both sides of the protocol

- Worker: `op_contracts.validate` (every op, before dispatch), `Session.sync` (untag), `length_input.evaluate`,
  `object_properties.check_expression_kind`.
- Window: `quantity.gd` `length_entry()` reads a typed Pull/Move value as `Units.evaluate_length` does and refuses an
  area or volume by name; `tag(kind)` writes the wire form. Nothing in the window sends tags yet (see migration).

## Tests

`worker/test_quantity.py` (88 checks, under freecadcmd) and `viewport/test_quantity.gd` (38 checks): the type,
FreeCAD conversions, typed entry, Properties expressions, contract coverage, tags, and every challenger finding.
Existing suites unchanged: op contracts 502, properties 158, length input 27 (all 2521 table cases), units 186.

## Challenger rounds

Six rounds. Round 1 found real crashes (a malformed op aborted the whole sync, a huge integer crashed validation,
Properties answers that aren't numbers crashed, board-step tags reached the journal). Rounds 2 to 6 found
progressively smaller things: a tag inside a board step got past the outer check, the window and worker disagreed on
adding 0, a computed 0 in the window could hide a unit error, then message wording and hash edge cases. Round 6 found
nothing in the latest fixes, only two older edge cases, which are fixed. Accepted and not fixed, listed for later:
tags inside nested geometry (a Plane's origin) are refused as bad geometry; FreeCAD returns `Shape.Area` and
`Shape.Volume` as bare floats, so an expression using them passes as mm; a conditional expression is checked on
today's answer only.

## Migration (nothing breaks)

1. Now: worker accepts tags; nothing sends them. Saved files hold bare numbers and are read as before.
2. Window sends tags for typed values (Pull/Move first). Needs a `docs/protocol.md` note and a protocol version bump,
   since an older worker would refuse a tag as a bad number. Old windows keep working with a new worker.
3. `hello` sends each field's unit (it sends only `creates`/`refers_to` today), so window builders can check their
   own ops in tests.
4. After PR #10 merges: the T345 share factor gets unit "number"; the tape measure fills cells through `require`.

## Open questions for William

- Angle as its own kind: the prototype says yes (an angle in a length cell is refused). FreeCAD agrees.
- Number and count rows now refuse answers with units: `Pad.Length` or `5 mm` in a pattern's Occurrences row used to
  be stored as a count, and now it's refused as a length. `Pad.Length / 1 mm` still works. Keep that?
- A bare number in a length entry stays in the default unit (2 → 2 in when inches are chosen). Keep.
