# Grid opacity on William's wheel replay and a fine distance sweep

The H505 handoff has the results. Run this script with either revision's viewport as
the Godot project. It reads the opacity sent to the shader by spacing, including
the two uniforms that set the old grid's opacity. There is no worker or model.

```sh
python3 tools/job.py run -- /Applications/Godot.app/Contents/MacOS/Godot --headless --path viewport \
  --script ../probes/H505-grid-fade/replay.gd -- "$HOME/Documents/Napkin/Feedback/2026-12-11 174016"
```

The replay uses the captured viewport dimensions and raw wheel factors. It starts at
the camera's default distance, feeds the earlier recorded wheel events to reach the
last 20 seconds, and measures each individual wheel event in that window. The
bundle supplies the final camera distance. Orbit, pan and cursor targeting do not
affect the opacity by spacing. The fine sweep uses about 0.4% distance increments
in each unit system at the same viewport size.
