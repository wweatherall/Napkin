# A-new-6 — In assembly mode two projects may use the same part file, and editing it in either chan...

Status: Active | Subject: Files, saving and undo | Principles: G02, G04 | Date: 2026-12-17
Replaces / replaced by: Refines A-new-1; fits A-new-2's flag-don't-guess rule
Where in the code: not in the app yet

In assembly mode two projects may use the same part file, and editing it in either changes it for both. When a project's part file has changed since you last had that project open or in view (in another project, another window or outside Napkin), Napkin flags it when you reopen or come back to the window, and offers to make an unlinked, unique copy of that file for this project.

Why: William, 2026-12-17 (voice), asked whether two projects using one part file should share it or each get a copy: 'it should allow you to edit the same file ... if it's been edited underneath your feet, like since the last time you've opened, or if it was in a different window, like when you click back to it or open it again, it should flag that to you. And offer you the chance to make an unlinked copy, your or a unique version. Of that file. For this usage.' Settles choice 5 of docs/probes/2026-12-17-assembly-mode-probe.md.
