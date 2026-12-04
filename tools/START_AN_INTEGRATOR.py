#!/usr/bin/env python3
"""Open a new integrator window on William's word (job.py start-integrator):
`START_AN_INTEGRATOR.py <your session name> [--anyway] ["<reason>"]`.
Only the session holding the integrator lock or the running hopper watcher may. Refused while an integrator window is
already open, unless --anyway (William said to start one beside it). The new one takes the lock with --william."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import job

sys.exit(job.main(["start-integrator", *sys.argv[1:]]))
