#!/usr/bin/env python3
"""Send a job to a chosen agent and model, past the routes and the quota floor (P84):
  SEND_A_JOB.py H0NN <agent>[:<model>] <your session name>
  SEND_A_JOB.py H0NN --cancel <your session name>
Only the session holding the integrator lock or the running hopper watcher may."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import job

sys.exit(job.main(["send", *sys.argv[1:]]))
