#!/usr/bin/env python3
"""Explicit target-dependent CMSIS-DAP stress diagnostics for MiniDAP."""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapError, DapLab, DapTimeout


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def swd_basic(iterations):
    lab = DapLab(timeout_ms=1500)
    dpidr = lab.swd_connect()
    log(f"connected SWD dpidr={dpidr:#010x}")
    if dpidr != 0x1BA01477:
        raise DapError(f"unexpected DPIDR {dpidr:#x}")

    t0 = time.perf_counter()
    for i in range(iterations):
        value = lab.dpidr()
        if value != dpidr:
            raise DapError(f"DPIDR changed at {i}: {value:#x}")
        if (i + 1) % 250 == 0:
            rate = (i + 1) / (time.perf_counter() - t0)
            log(f"dpidr {i + 1}/{iterations}, {rate:.0f}/s")
    log(f"dpidr loop done in {time.perf_counter() - t0:.2f}s")

    # Exercise different clocks while doing live transfers.
    for khz in (100, 500, 1000, 2000, 4000, 8000, 12000, 16000, 24000, 1000):
        lab.clock(khz * 1000)
        value = lab.read_mem32(0xE000ED00)
        log(f"clock {khz:5d} kHz -> CPUID {value:#010x}")
    log("done")
    os._exit(0)


def swd_connects(iterations):
    # One HID handle, repeated SWD line resets and connect/disconnect cycles.
    lab = DapLab(timeout_ms=1500)
    for i in range(iterations):
        dpidr = lab.swd_connect()
        if dpidr != 0x1BA01477:
            raise DapError(f"bad DPIDR at {i}: {dpidr:#x}")
        lab.disconnect()
        if (i + 1) % 100 == 0:
            log(f"connect/disconnect {i + 1}/{iterations}")
    log("done")
    os._exit(0)


def swd_resets(iterations):
    lab = DapLab(timeout_ms=2500)
    lab.swd_connect()
    for i in range(iterations):
        status, elapsed = lab.reset_target(timeout_ms=2500)
        if status != 0:
            raise DapError(f"reset status {status:#x} at {i}")
        # Reset leaves the debug port disconnected in some firmwares.
        lab.swd_connect()
        value = lab.read_mem32(0xE000ED00)
        if value != 0x411FC231:
            raise DapError(f"bad CPUID after reset {i}: {value:#x}")
        if (i + 1) % 50 == 0:
            log(f"reset {i + 1}/{iterations}, last {elapsed:.1f} ms")
    log("done")
    os._exit(0)


def jtag_basic(iterations):
    lab = DapLab(timeout_ms=1500)
    lab.connect(2)
    status = lab.jtag_configure([4, 5])
    log(f"connected JTAG, configure status={status}")
    for i in range(iterations):
        # 8 TMS bits through TLR, then a 32-bit TDO capture of arbitrary data.
        lab.jtag_sequence([(8, True, True, [1] * 5 + [0] * 3)])
        lab.jtag_sequence([(32, False, True, 0xA5A5A5A5)])
        if (i + 1) % 100 == 0:
            log(f"jtag sequence {i + 1}/{iterations}")
    log("done")
    os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True,
                    choices=["swd_basic", "swd_connects", "swd_resets", "jtag_basic"])
    ap.add_argument("--iterations", type=int, default=1000)
    args = ap.parse_args()
    try:
        if args.mode == "swd_basic":
            swd_basic(args.iterations)
        elif args.mode == "swd_connects":
            swd_connects(args.iterations)
        elif args.mode == "swd_resets":
            swd_resets(args.iterations)
        elif args.mode == "jtag_basic":
            jtag_basic(args.iterations)
    except (DapTimeout, DapError) as exc:
        log(f"FAILED: {type(exc).__name__}: {exc}")
        os._exit(2)


if __name__ == "__main__":
    main()
