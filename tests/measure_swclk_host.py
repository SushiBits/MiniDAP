#!/usr/bin/env python3
"""Host-side estimate of SWCLK frequency.

Each SWJ_Sequence command carries 128 clocks and one HID round trip.  Subtract
a baseline of DAP_Info round trips (same 64-byte HID transport) to estimate the
clock time.  This is not a scope replacement, but it is enough to see whether
the requested/actual clock is in the right ballpark and where the fast path
kicks in.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

N = 1000
BITS = 128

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

    for freq in (100000, 200000, 500000, 1000000, 2000000,
                 4000000, 8000000, 12000000, 16000000, 24000000):
        lab.clock(freq)
        t0 = time.perf_counter()
        for _ in range(N):
            lab.swj_sequence([1] * BITS)
        total = time.perf_counter() - t0
        clk_time = total - baseline
        if clk_time > 0.002:
            actual = N * BITS / clk_time
            print(f"requested {freq:>8d} Hz  est {actual:>10.0f} Hz  "
                  f"seq_total {total*1000:.1f} ms  clock_part {clk_time*1000:.1f} ms",
                  flush=True)
        else:
            print(f"requested {freq:>8d} Hz  fast path / below measurement noise  "
                  f"seq_total {total*1000:.1f} ms", flush=True)
    os._exit(0)
