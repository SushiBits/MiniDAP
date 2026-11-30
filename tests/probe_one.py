#!/usr/bin/env python3
"""Single DAP_Info query that exits immediately without touching HID cleanup."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

if __name__ == "__main__":
    lab = DapLab(timeout_ms=3000)
    resp, elapsed = lab.raw([0x00, 0x01], timeout_ms=3000)
    print(f"resp={resp[:16].hex(' ')} elapsed={elapsed:.2f}ms", flush=True)
    os._exit(0)
