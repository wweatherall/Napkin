H820: every tool, every state, every typed form: what the measurements box does with the text, which characters reach it, its label, and what the key overlay is told. Findings: H820's Response.

`table.gd` is a headless script. `before.txt` is main at a8403d70, with `route()` copied from measure_box.gd `apply()` as it stood.
`after.txt` comes from the same states and texts, with `route()` asking the tool's `takes()` and `measure_box.gd` `read()`.

    cp probes/H820-typed-forms/table.gd viewport/h820_table.gd
    /Applications/Godot.app/Contents/MacOS/Godot --headless --path viewport --script res://h820_table.gd > probes/H820-typed-forms/after.txt
    rm viewport/h820_table.gd
    diff probes/H820-typed-forms/before.txt probes/H820-typed-forms/after.txt
