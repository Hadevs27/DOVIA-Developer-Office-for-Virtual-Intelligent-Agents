#!/usr/bin/env python3
"""Run performance smoke against an isolated DOVIA instance and print JSON."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dovia.perf import run_perf_smoke  # noqa: E402

if __name__ == "__main__":
    print(json.dumps(run_perf_smoke(), indent=2))
