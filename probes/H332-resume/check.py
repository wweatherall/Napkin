import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import launch
cmd = launch.resume_command("claude", "claude --resume abc", "/wt", "/p.txt", space="x", root="/r", full=True)
print(cmd)
assert cmd.index('"$(cat') < cmd.index("--add-dir"), "prompt must come before --add-dir"
print("ok")
