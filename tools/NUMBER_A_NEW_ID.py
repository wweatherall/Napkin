#!/usr/bin/env python3
"""number_ids.py, then `handoff.py check` (H462): the Touches errors, suggestions and overlaps of the briefs not yet
committed print here, before the commit, not after it."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import number_ids

number_ids.main()
if not {"-h", "--help", "--dry-run"} & set(sys.argv[1:]):
    sys.stdout.flush()
    here = os.path.dirname(os.path.abspath(__file__))
    sys.exit(subprocess.run([sys.executable, os.path.join(here, "handoff.py"), "check"]).returncode)
