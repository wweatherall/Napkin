# Probe: what a bare typed number means

2026-12-17. A follow-up to the units probe (`2026-12-17-units-probe.md`, PR #11). William asked: "Can you do a probe on like different types of meanings that could be possible when we're typing bare numbers?"

A bare number is a number typed with no unit: `24`, `3/4`, `÷2`, `8`. This note covers four things: what such a number could mean, what Napkin does with it today, what other modellers do, and a recommendation. Where a choice is William's, it is marked **Choice**.

## Recommendation in one paragraph

Keep one rule per kind of field, and show the rule in the field before anything is typed. A length field reads a bare number in the model's units (I59, already the rule). An angle field reads degrees. A count field reads a whole number. A share (a link's ÷ or ×) reads a plain factor. Inside an expression, a bare number beside `*` or `/` is a plain factor, and inside `sin`, `cos` or `tan` it is degrees. Never guess from the size of the number, and never from the last unit typed: both make the same keys mean different things on different days.

The probe found two places that break the first rule today. Both are small fixes, listed under "What to change".

## The possible meanings

| Meaning | Example | Risk |
|---|---|---|
| **Model units** (I59) | `24` in a feet-and-inches model is 24″ | Low. You see the units everywhere in that model. The first-ever bare number already asks for a unit (I70). |
| **A fixed unit (mm)** | FreeCAD reads `24` in a Length property as 24 mm | High in an inch model: the same keys give a part 25 times smaller. |
| **Last unit typed** | you typed `600mm` once, so `24` is 24 mm | High. The meaning drifts with history nobody can see. Napkin uses this only once, to pick a new model's units (I67), which is safe because it sets the model's units for good. |
| **The unit of the cell or face it relates to** | the cell shows `1' 6"`, so `24` is 24″; or a linked face, so `÷2` is half of it | Fine when it matches the model units. Risky when a cell shows a unit of its own, such as the native FreeCAD rows, which show mm. |
| **Inferred from size** | `3` must be inches, `300` must be mm | Very high. It is silently wrong at the edges (is `40` inches or mm?). No CAD program does this. Rejected. |
| **A count** | polygon sides `8`, copies `5x` | Low when the field says it counts (I73 shows "Sides"), or a suffix marks it (`8s`, `5x`, `/5`). |
| **A scale or share** | `÷2` on a linked value; SketchUp's Scale tool | Low when an operator marks it (`÷2`, `×1.5`). A bare `2` in a length field must never become a factor. |
| **A percentage** | `50%` | Not used yet. If added, it needs its `%`. |
| **Degrees or radians** | `sin(30)`, rotate `30` | Degrees everywhere: FreeCAD, Onshape and Fusion all show angles in degrees. Radians only with `rad`. |

## What Napkin does today, checked here

- **Measurements box, length:** model units (I59). A first-ever bare number in a model with no units asks for a unit (I70). A typed unit always wins.
- **Measurements box, angle:** Rotate and the Centre Arc sweep take degrees.
- **Measurements box, counts and modifiers:**
  - `5x` and `/5` set copies (Move I14, Rotate, Guide).
  - `8s`, or a whole number typed before the click, sets polygon sides (I73).
  - `50r` sets an arc's radius (I60).
- **Linked values (T345, PR #10):** `÷2` / `×2` after a face link is a plain factor (a share). Only `÷0` is refused.
- **Inside a typed expression** (worker `length_input`, which the window hands anything it can't answer):
  - `2 * 10 mm` = 20 mm and `10 mm / 2` = 5 mm. The bare number is a factor, which is right.
  - `10 mm * sin(30)` = 5 mm. Inside trig the bare number is degrees, as in FreeCAD and Onshape.
  - `3 + 4` in an inch model = 7″. A whole bare expression takes the model's units, which is right.
  - **`5 + 10 mm` = 15 mm in an inch model.** The reason is Napkin's own rule for a sole unit at the end (I35: `1-1/2"` is (1 - 1/2)″), which reads it as (5 + 10) mm. **`10 mm + 5` is refused** with FreeCAD's raw "Unit mismatch" text. Same numbers, flipped order, two different answers.
  - **`1' 6` and `1' + 6` are refused**, with FreeCAD's raw "Unit mismatch" text. A woodworker typing either means 1′ 6″. Only `1' 6"`, with the inch mark, works.
- **Properties, Napkin's own rows** (location, sizes): the window's prediction used the model's units, but every value edit reached the worker without a unit, so the worker read a bare number as mm. (Corrected after the probe was first written.)
- **Properties, native FreeCAD rows:**
  - **A length row's Value mode reads a bare number as mm** (`object_properties.apply` calls `evaluate(text)` with the default `mm`). In an inch model, `24` in the Properties length cell is 24 mm, while `24` in the measurements box is 24″.
  - Those rows show their value in mm, so the cell is at least honest about it.
  - Expression mode follows FreeCAD: a bare number in a Length is mm.
  - Number rows read plain numbers, angle rows read degrees, and integer rows need a whole number.
- **On the wire** (this PR): an untagged number is read as the field's declared kind. A tag of the wrong kind is refused.

## What other modellers do

- **SketchUp:**
  - A bare number in the Measurements box is in the model's units.
  - A typed unit overrides them: "you can change the type of unit of measurement by specifying the new unit type when typing in a value".
  - `3x` / `3*` make an external array and `3/` an internal one.
  - Two things here are from use, not stated on the help page: the Scale tool reads a bare number as a factor and a number with a unit as a target length, and `24s` sets a circle's sides.
- **Onshape:**
  - "Default units dictate the unit when no other unit is entered in the numeric field."
  - In an expression a bare number added to a length is an error: `3+3in` is invalid "because unitless+unit does not compute". `3mm+2.5in` is fine.
  - Trig "functions are in degrees, not radians": `sin(30)` = `sin(30 deg)`. asin/acos/atan return degrees.
- **Fusion:**
  - A bare number is in the user's active unit ("3" is 3 in with inches active).
  - A unit suffix always wins. "3/2" is 3 of the active unit divided by 2.
  - Angles are degrees for users.
  - The page doesn't say what `10 + 5 mm` does.
- **FreeCAD 1.1.3** (checked here):
  - A bare number in a Length property or expression is mm, whatever the user's unit schema shows.
  - `5 + 10 mm` is 15 mm, but `10 mm + 5` is an error.
  - A bare number inside trig is degrees.
  - Spreadsheet cells keep bare numbers unitless.

Every one of them reads a bare number by the field's kind and the document's units. None guesses from the number's size or from the last unit typed. Onshape is the strictest inside expressions; FreeCAD is the loosest, and lopsided.

## What to change (small, each its own job)

1. **Native Properties length rows read model units** like every other length field. Pass the model's default unit with the edit, and show the row in model units. The worker's `evaluate` already takes `default_unit`.
   - **Choice:** do this (my pick, by G06 and I59), or keep native rows in FreeCAD's mm and label the cell "mm" so the difference is visible.
2. **A bare number added to a length, inside an expression.** Today `5 + 10 mm` and `10 mm + 5` give different answers. Pick one rule and apply it on both sides:
   - **(a) Model units:** `1' 6` and `1' + 6` = 1′ 6″ and `5 + 10 mm` = 5″ + 10 mm. This is my pick: it is what a woodworker means, and it matches I59. The window can do it before FreeCAD sees the text, by writing the model's unit onto a bare number that is added to a length.
   - **(b) Refuse,** as Onshape does, with plain words: "Give the 6 a unit, like 6 in".
   - In both, `*` and `/` keep a bare number as a factor, and `0` stays allowed anywhere.
3. **No new meanings without a mark.** A count needs its field's label or a suffix (`s`, `x`, `/`), a share needs `÷` or `×`, and a percentage needs `%`. A bare number in a length field is always a length.

## What William decided, and what was done (2026-12-17)

William accepted both suggestions (I-new-1):

- **Properties length cells read a bare number in the model's units.** `property_edit` (value mode) and `unfit` ops now carry `default_unit`; old ops without it read mm, so replay is unchanged. Native rows still show FreeCAD's text, which keeps its unit (`60 mm`), so an edited prefill means what it says.
- **A bare number after a unit-ed part, or added to a length, is in the model's units.** `1' 6` is 1′ 6″ (a number after a feet mark is always inches), and `10 mm + 5` in an inch model is 10 mm + 5″. This holds at each bracket level and in each function argument. Beside `*` or `/` a bare number stays a factor, and all-bare arithmetic takes the model's unit as before.
- **Feet and inches are one value:** `2 * 1' 6` is 36″ and `2' 3 - 1' 6` is 9″, and a leading minus covers only the measure it is on. Feet can be a fraction or a mixed number (`1 1/2' 6`). A fraction written tight after feet is inches (`1' 1/4`); with spaces it divides (`1' 6 / 2` is 9″). After inches nothing smaller is understood, so `1in 6`, `1' 6" 2` and a bare bracket like `1' (6)` are refused with "Give the number after inches its own unit". `1'-6` is 1′ minus 6 model units (I35: a minus subtracts).
- **A ratio of lengths is refused,** not read as a length: `10 mm / 2 mm` used to give 5 mm (or 5 ft in a foot model).
- **Kept:** a sole unit at the end covers the arithmetic before it (I35), so `5 + 10 mm` stays 15 mm. Changing it would change what `1-1/2"` means.
- The worker and the window do the same rewrite; the window still answers at least 95% of FreeCAD's lengths at once.

## Known limits found on the way

Measures written side by side add, but the sum isn't one value: `2 * 1' 6" 2"` is 2 × 1′ 6″ + 2″. Rare enough to leave.

After feet, only a whole-number fraction counts as inches: `1' 6 / 2"` is 1′ 3″, but `1' 2.5 / 2"` is refused. It is refused, never misread.

`10 * sin(30 deg) + 5 mm` is refused as a unit mismatch (it was before too), while `10 * sin(30) + 5 mm` is 10 mm.

FreeCAD wraps whole numbers of 2³¹ and more round to a negative number, so a typed length now refuses them.

FreeCAD binds a unit to the nearest number. So `pi/6 rad` is pi/(6 rad), and `sin(pi/6 rad)` fails. `sin(pi / 6 * 1 rad)` works. The typed-length check now says this in plain words (see the units probe).

A near cousin, not a bare number: `1'-6"` is read as 1′ minus 6″ (152.4 mm, a tested case), while on a drawing it
usually means 1′ 6″. Worth a line in the choices above if it trips anyone.
