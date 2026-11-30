#!/usr/bin/env python3
"""Amplify fast-path SWCLK measurements with 255-bit sequences."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

N = 5000
BITS = 255

if __name__ == "__main__":
    lab = DapLab(timeout_ms=3000)
    lab.connect(1)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([0] * 8)
    lab.clock(1000000)

    t0 = time.perf_counter()
    for _ in range(N):
        lab.info(1)
    baseline = time.perf_counter() - t0
    print(f"baseline {baseline/N*1000:.3f} ms/command", flush=True)

    for freq in (200000, 1000000, 4000000, 8000000, 12000000, 24000000):
        lab.clock(freq)
        t0 = time.perf_counter()
        for _ in range(N):
            lab.swj_sequence([1] * BITS)
        total = time.perf_counter() - t0
        extra = total - baseline
        print(f"requested {freq:>8d} Hz  total {total*1000:.1f} ms  "
              f"extra {extra*1000:.1f} ms  "
              f"implied_min_freq {N*BITS/max(extra, 1e-9):.0f} Hz",
              flush=True)
    os._exit(0)
