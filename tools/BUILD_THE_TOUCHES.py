#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brief_touches

sys.exit(brief_touches.main(sys.argv[1:]))
