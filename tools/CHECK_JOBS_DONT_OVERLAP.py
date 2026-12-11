#!/usr/bin/env python3
"""handoff.py overlaps: files two open jobs both touch. For briefs not yet committed, `handoff.py check` (which
NUMBER_A_NEW_ID.py runs) prints their overlaps with what BUILD_THE_TOUCHES finds missing, before the commit (H462)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handoff

sys.argv[1:1] = ["overlaps"]
handoff.main()
