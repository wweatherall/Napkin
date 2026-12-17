# A-new-5 — In assembly mode a component inside a component is a sub-assembly: the outer component ...

Status: Active | Subject: Files, saving and undo | Principles: G02 | Date: 2026-12-17
Replaces / replaced by: Refines A-new-1 and A-new-3
Where in the code: not in the app yet

In assembly mode a component inside a component is a sub-assembly: the outer component gets its own assembly file, holding its parts as their own files, and that file sits in the project's assembly alongside the other components. William framed this as keeping the organisation conceptually clean, not as a hard rule.

Why: William, 2026-12-17 (voice): 'if you're doing a component inside a component in the assembly mode, it should, I feel like by the logic of it, have like what's an equivalent to an assembly file for that component, like nested in the assembly file. With all the other components.' Checked headless on FreeCAD 1.1.3: an Assembly::AssemblyLink in the main assembly links an Assembly in another file (rigid by default); reopening the main file loads all three files with the right placement. Settles choice 10 of docs/probes/2026-12-17-assembly-mode-probe.md.
