#!/usr/bin/env python3
"""Commit an edit to tools/hopper_settings.toml on main, after checking it reads cleanly (P-new-1):
  SAVE_THE_HOPPER_SETTINGS.py <your session name> "<what William asked for>"
Only the session holding the integrator lock or the running hopper watcher may."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import job

sys.exit(job.main(["save-settings", *sys.argv[1:]]))
