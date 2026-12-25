Lists everything Napkin's menus, toolbar, hints, keycaps and keys say and do, so two checkouts can be compared (H819, T589).

    probes/H819-commands/run.sh scratch/before.json        # in one checkout (about 20 s; it opens one test window)
    probes/H819-commands/run.sh scratch/after.json         # in the other
    python3 probes/H819-commands/compare.py scratch/before.json scratch/after.json

Four modes: left-hand keys off, then on with QWERTY, Dvorak and AZERTY. In each: the whole menu bar, every toolbar button
and arrow list and the right-click menu (nothing, one board, two boards and a group selected, and all hidden); every
tool's hint and toolbar note in each variant; the overlay's keycaps; and what each letter runs under seven sets of
modifiers (a stand-in for the menus records it, so nothing opens). `command_lists.gd` is a quick section only while
run.sh runs, so it never joins the test lanes. File > Export's list is filled in as it opens, so the bar's copy shows
the text from startup.

H819's result, adbd09b0 against the job's branch: differences.txt.
