# H279 startup timing and protocol 27 fallback

Measures launch to hello in the packed graphical app and checks that a source window beside a real protocol 27 worker starts a compatible private worker. Findings are in H279's Result.

Build with `tools/BUILD_THE_APP.sh`. From the worktree run `python3 probes/H279-hello-startup/run.py`. The app timing runs open fresh test models one at a time, with their own worker. The fallback run gives the source window its own settings and FreeCAD files. Logs and copied sources go in the worktree's scratch directory.
