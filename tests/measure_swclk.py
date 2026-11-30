#!/usr/bin/env python3
"""Generate a gated train of SWCLK pulses and snapshot the target-side count.

Target firmware: fw/clock_probe.c (SWDIO high = count, low = snapshot).
Run this, then read g_probe at 0x20000000 with OpenOCD.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--freq", type=int, default=100000)
    ap.add_argument("--sequences", type=int, default=100)
    ap.add_argument("--bits", type=int, default=128)
    args = ap.parse_args()

    lab = DapLab(timeout_ms=3000)
    lab.connect(1)
    # Initial SWD line reset; target may snapshot this, it is re-armed below.
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([0] * 8)

    # Hold SWDIO low long enough for the target to re-arm.
    lab.pins(0x00, 0x02, 0)
    time.sleep(0.05)
    # Drive SWDIO high: gate opens and the target clears its counter.
    lab.pins(0x02, 0x02, 0)
    lab.clock(args.freq)

    t0 = time.perf_counter()
    bits = [1] * args.bits
    for _ in range(args.sequences):
        lab.swj_sequence(bits)
    elapsed = (time.perf_counter() - t0) * 1000

    # Gate low: target snapshots count/first/last.
    lab.pins(0x00, 0x02, 0)
    time.sleep(0.01)
    print(
        f"freq={args.freq} sequences={args.sequences} bits={args.bits} "
        f"expected_clocks={args.sequences * args.bits} host_ms={elapsed:.2f}",
        flush=True,
    )
    os._exit(0)
