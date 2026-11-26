# SOVEREIGN INDIVIDUAL LICENSE – Version 1.0
# Copyright (c) 2026 DayzConfigMaster & landracer. All Rights Reserved.
# https://github.com/landracer/DayZConfigMaster/LICENSE

"""`python -m dayzconfigmaster` — CLI entry point (same as the `dzl` script)."""

import sys

from dayzconfigmaster.cli.handler import main

if __name__ == "__main__":
    sys.exit(main())
