# A-new-2 — In assembly mode a link is directional, from the face you pulled to the object you pull...

Status: Active | Subject: Files, saving and undo | Principles: G02, G04 | Date: 2026-12-17
Replaces / replaced by: Extends T334 and A-new-1 to assembly mode; replaces the probe's refuse-at-open rule
Where in the code: probes/assembly-mode/assembly_mode.py (prototype differs: see the design note)

In assembly mode a link is directional, from the face you pulled to the object you pulled it into (T334's face link, across files). Moving that object keeps the link and the pulled face follows it. Moving the part that owns the pulled face keeps the link too. Moving the linked face itself breaks the link (it becomes a plain number, as when a link is deleted). Files touched outside Napkin are not refused: assembly mode opens plain FreeCAD files and can take in many of them as components; where an outside change leaves a link that no longer fits, Napkin flags it rather than guessing.

Why: William, 2026-12-17 (voice): 'the link is directional. So when I pull a face into another object, it links the face I pulled to that object. So that object, if it's moved, it does not break the link. ... if I move the object, the face is going to stay linked. But if I move the face will disconnect.' And: 'the whole point of all of this is that it works with FreeCAD files. So it should in assembly mode, you'll like be able to scoop up a bunch of FreeCAD files.' Settles choices 3 and 6 of docs/probes/2026-12-17-assembly-mode-probe.md.
