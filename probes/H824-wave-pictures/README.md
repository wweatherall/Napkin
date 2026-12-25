Both board waves (new board, edit) stopped at the same four moments, to compare two checkouts pixel by pixel (H824, T593).

    probes/H824-wave-pictures/waves.sh <checkout> <folder>     # outside the sandbox: it opens a window, about 10 s
    Godot --headless --script $PWD/probes/H824-wave-pictures/same.gd -- <before> <after>

Result: before and after the two shaders shared `wave_board.gdshaderinc`, all eight pictures are the same above the status
bar, whose round-trip time changes from run to run. The door with its wave (probes/H808-looks) too.
