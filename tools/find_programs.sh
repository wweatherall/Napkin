# Sourced by the shell scripts: sets FC (FreeCAD's command-line program) and GD (Godot) from tools/find_programs.py.
# Exported, so what a script starts, a test's copy of these scripts with another HOME included, uses the same two.
{ read -r FC; read -r GD; } < <(PYTHONDONTWRITEBYTECODE=1 python3 "$(dirname "${BASH_SOURCE[0]}")/find_programs.py")
export NAPKIN_FREECAD="$FC" NAPKIN_GODOT="$GD"
