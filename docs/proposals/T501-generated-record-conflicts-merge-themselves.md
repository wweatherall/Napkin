# T501: Generated-record conflicts merge themselves: when a job's comitatus companion conflicts with main only in generated records (BOARD.md, handoff-archive.md, and any other path in integrate.py's IGNORED list), MERGE_THE_BATCH resolves them by taking main's copy and rebuilding, instead of leaving the job unmerged with 'merge main into the job's comitatus branch first'. A conflict in any other file still stops that job. Add a test in test_merge.py: a companion that conflicts only in BOARD.md and handoff-archive.md merges in one batch run. Tonight the integrator did this by hand for H721 and H722 (git merge main (draft)

Generated-record conflicts merge themselves: when a job's comitatus companion conflicts with main only in generated records (BOARD.md, handoff-archive.md, and any other path in integrate.py's IGNORED list), MERGE_THE_BATCH resolves them by taking main's copy and rebuilding, instead of leaving the job unmerged with 'merge main into the job's comitatus branch first'. A conflict in any other file still stops that job. Add a test in test_merge.py: a companion that conflicts only in BOARD.md and handoff-archive.md merges in one batch run. Tonight the integrator did this by hand for H721 and H722 (git merge main; git checkout --theirs on both files).

## What changes

## Examples

## Checks

