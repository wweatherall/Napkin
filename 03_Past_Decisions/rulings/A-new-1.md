# A-new-1 — Assembly mode is a separate app, Napkin Assembly, launched from its own icon, that feel...

Status: Active | Subject: Files, saving and undo | Principles: G02, G09 | Date: 2026-12-17
Replaces / replaced by: Refines A44 for assembly mode; keeps I103
Where in the code: probes/assembly-mode/assembly_mode.py (prototype); not in the app yet

Assembly mode is a separate app, Napkin Assembly, launched from its own icon, that feels exactly like Napkin. The only difference: every component you make in it is a new .FCStd file, and the components go together in a FreeCAD Assembly in the project's folder. A44 holds for each file (a project is a folder of them); I103 holds, since there is no new kind of group: the mode decides that a component is a file.

Why: William, 2026-12-17 (voice): 'it would feel exactly the same to use as napkin normally does ... the only difference is that when you make new components, they're new files, and they go together with an assembly. In assembly mode. In FreeCAD.' Earlier on the same call: 'an entirely separate mode or app almost ... make an icon for it ... You click to launch this thing.' Settles choice 1 of docs/probes/2026-12-17-assembly-mode-probe.md.
