#!/usr/bin/env python3
"""The integrator's heartbeat on one screen: what needs you (with the command), quota, hopper (`job.py tick`, H321)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import job

sys.exit(job.main(["tick", *sys.argv[1:]]))
