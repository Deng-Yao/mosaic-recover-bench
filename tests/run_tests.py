"""Tiny test runner so the test-suite works without pytest installed.

Usage:  python tests/run_tests.py
"""
from __future__ import annotations
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_engine  # noqa: E402

if __name__ == "__main__":
    names = [n for n in dir(test_engine) if n.startswith("test_")]
    failed = 0
    for n in names:
        try:
            getattr(test_engine, n)()
            print(f"PASS {n}")
        except Exception:
            failed += 1
            print(f"FAIL {n}")
            traceback.print_exc()
    print(f"\n{len(names) - failed}/{len(names)} passed")
    sys.exit(1 if failed else 0)
