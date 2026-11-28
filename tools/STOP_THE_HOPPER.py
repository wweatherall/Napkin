#!/usr/bin/env python3
"""Stop the running hopper (job.py hopper-stop): `STOP_THE_HOPPER.py <your session name> ["<reason>"]`.
Only the session holding the integrator lock or the running hopper watcher may; workers already running carry on.
The reason is kept: the job board shows it until a hopper starts again, so nobody restarts one stopped on purpose."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import job

sys.exit(job.main(["hopper-stop", *sys.argv[1:]]))
