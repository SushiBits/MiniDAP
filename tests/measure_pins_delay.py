#!/usr/bin/env python3
"""Measure DAP_SWJ_Pins wait time.  Intentionally uses os._exit so a wedged
adapter cannot trap the process in HID cleanup."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

if __name__ == "__main__":
    lab = DapLab(timeout_ms=30000)
    lab.connect(1)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([0] * 8)
    print("wait_us,elapsed_ms,response", flush=True)
    for us in (0, 100, 500, 1000, 2000, 5000, 10000):
        cmd = [
            0x10, 0x00, 0x00,
            us & 0xFF, (us >> 8) & 0xFF, (us >> 16) & 0xFF, (us >> 24) & 0xFF,
        ]
        t0 = time.perf_counter()
        response, _ = lab.raw(cmd, timeout_ms=30000)
        elapsed = (time.perf_counter() - t0) * 1000
        print(f"{us},{elapsed:.2f},{response[:4].hex(' ')}", flush=True)
    os._exit(0)
