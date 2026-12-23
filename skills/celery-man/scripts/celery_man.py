#!/usr/bin/env python3
"""Direct entry point for the self-contained Celery Man Agent Skill."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cli  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(cli.main())
