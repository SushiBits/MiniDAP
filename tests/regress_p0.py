#!/usr/bin/env python3
"""Regression for the two P0 fixes: clock-zero guard and SWJ_Pins wait unit."""
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

if __name__ == "__main__":
    lab = DapLab(timeout_ms=3000)
    print("connect_swd", flush=True)
    print("dpidr", hex(lab.swd_connect()), flush=True)

    status = lab.clock(0)
    print("clock0_status", status, flush=True)
    if status != 0xFF:
        print("P0_1_FAIL: expected DAP_ERROR (255)", flush=True)
    else:
        print("P0_1_STATUS_OK", flush=True)
        print("dpidr_after_clock0", hex(lab.dpidr()), flush=True)
        print("P0_1_TRANSFER_OK", flush=True)

    lab.clock(1000000)
    print("clock_restored", flush=True)

    for wait_us in (0, 100, 1000, 10000):
        samples = []
        for _ in range(5):
            t0 = time.perf_counter()
            lab.raw([0x10, 0x00, 0x00,
                     wait_us & 0xFF, (wait_us >> 8) & 0xFF,
                     (wait_us >> 16) & 0xFF, (wait_us >> 24) & 0xFF],
                    timeout_ms=3000)
            samples.append((time.perf_counter() - t0) * 1000)
        print(f"pins_wait_us={wait_us} median_ms={statistics.median(samples):.3f} "
              f"min_ms={min(samples):.3f} max_ms={max(samples):.3f}", flush=True)

    os._exit(0)
