# T341: One test selection for every runner (from an outside review, 2026-12-11). tools/gate.sh and tools/featuretest.sh each carry their own copy of the changed-files -> tests mapping, and the copies have drifted: the gate maps files named in tools tests (H499), featuretest maps a new worker/<stem>.py to worker/test_<stem>.py (draft)

One test selection for every runner (from an outside review, 2026-12-11). tools/gate.sh and tools/featuretest.sh each carry their own copy of the changed-files -> tests mapping, and the copies have drifted: the gate maps files named in tools tests (H499), featuretest maps a new worker/<stem>.py to worker/test_<stem>.py; so the gate records 'full, unmapped' for runs where only dense + covering tests ran (seen at the H488/H494 merge: viewport/cuts.gd, ghosts.gd, .uid files). Move the selection into one Python module (tools/test_scope.py is the natural home) that both call; the gate's record says the tests actually run and any stage skipped. Also: the nightly Python mutation runner hit stale-inventory errors Dec 8-11 and seven worker test files are missing from tests/test_inventory.json; regenerate the inventory where discovery changes so it can't go stale.

## What changes

## Examples

## Checks

