Whether FreeCAD rewrites a Plans page's saved objects when it saves a board edit (H842; findings in the job's Result).

Found: after a board edit only the `status` attribute of the page's KeepUpdated and NapkinViews properties differs
(FreeCAD's touched bits); moving a view changes that view's XML. So `journal_file.drawing_digest` leaves `status` out,
and a Napkin save records it as `NapkinDrawingSha256`.

Rerun from the worktree: `python3 "$COMITATUS"/09_Tools/engine/job.py run -- python3 probes/H842-plans-merge/drawing_xml.py`
