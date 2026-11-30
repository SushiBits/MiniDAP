#!/usr/bin/env python3
"""Estimate actual SWCLK from the slope of command time vs sequence length.

Using several bit counts removes the fixed HID round-trip from the estimate:
  time(bits) = fixed + bits / f
The slope is the SWCLK period, so f = 1 / slope.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

N = 1000
BIT_COUNTS = (8, 32, 64, 128, 255)


def fit_slope(xs, ys):
    n = len(xs)
    sx = sum(xs)
    sy = sum(ys)
    sxx = sum(x * x for x in xs)
    sxy = sum(x * y for x, y in zip(xs, ys))
    den = n * sxx - sx * sx
    return (n * sxy - sx * sy) / den if den else 0.0


if __name__ == "__main__":
    lab = DapLab(timeout_ms=3000)
    lab.connect(1)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([1] * 56)
    lab.swj_sequence([0] * 8)

    print("requested_hz,bits,per_cmd_ms", flush=True)
    for freq in (100000, 150000, 200000, 300000, 500000, 1000000, 2000000):
        lab.clock(freq)
        xs, ys = [], []
        for bits in BIT_COUNTS:
            t0 = time.perf_counter()
            for _ in range(N):
                lab.swj_sequence([1] * bits)
            per_cmd_ms = (time.perf_counter() - t0) * 1000 / N
            xs.append(bits)
            ys.append(per_cmd_ms)
            print(f"{freq},{bits},{per_cmd_ms:.4f}", flush=True)
        slope_ms_per_bit = fit_slope(xs, ys)
        if slope_ms_per_bit > 1e-5:
            print(f"RESULT {freq} Hz -> {1000.0/slope_ms_per_bit:.0f} Hz "
                  f"(slope {slope_ms_per_bit*1000:.3f} us/bit)", flush=True)
        else:
            print(f"RESULT {freq} Hz -> fast path / below noise", flush=True)
    os._exit(0)
