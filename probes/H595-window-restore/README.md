Checks whether a windowed test skips macOS state restoration on a fresh bundle ID. Findings in H595.

On an APFS Mac after the quick parse check, run
`python3 tools/job.py run -- bash probes/H595-window-restore/smoke.sh` from the job root.
The probe clones Godot into scratch and signs only the copy. It runs the registry
section without and with the launch argument. Compare the two vp1.log files.
Only the second should report that existing state will be left alone. Neither
should persist the preference. This doesn't recreate a crash or a modal alert.
