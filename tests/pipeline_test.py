#!/usr/bin/env python3
"""Pipeline multiple HID reports before reading the first response.

This probes the one-deep request/response staging described by the firmware:
A response is pending, a second request may be accepted but must not be
processed until the response is taken.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import dap_hid
from dap_lab import DapLab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", type=int, default=2)
    args = ap.parse_args()

    lab = DapLab(timeout_ms=3000)
    print("connect", flush=True)
    lab.swd_connect()

    commands = [
        [0x00, 0x01],              # DAP_Info vendor
        [0x05, 0x00, 0x01, 0x02],  # DAP_Transfer read DPIDR
        [0x00, 0x04],              # DAP_Info firmware
        [0x00, 0x02],              # DAP_Info product
        [0x00, 0x01],              # extras, in order
        [0x00, 0x04],
        [0x00, 0x02],
        [0x00, 0x01],
    ]
    if args.reports > len(commands):
        commands += [[0x00, 0x01]] * (args.reports - len(commands))
    commands = commands[:args.reports]

    dev = lab.dev
    for index, cmd in enumerate(commands):
        payload = bytes([0]) + bytes(cmd).ljust(dev.out_len - 1, b"\0")
        buf = dap_hid.ctypes.create_string_buffer(payload, len(payload))
        t0 = time.perf_counter()
        try:
            n = dev._io(dap_hid.kernel32.WriteFile, buf, len(payload), 3000)
            print(f"WRITE {index} {bytes(cmd).hex(' ')} -> {n} "
                  f"({(time.perf_counter()-t0)*1000:.2f} ms)", flush=True)
        except TimeoutError:
            print(f"WRITE {index} TIMEOUT after "
                  f"{(time.perf_counter()-t0)*1000:.2f} ms", flush=True)
            os._exit(3)

    for index in range(len(commands)):
        inbuf = dap_hid.ctypes.create_string_buffer(dev.in_len)
        t0 = time.perf_counter()
        try:
            n = dev._io(dap_hid.kernel32.ReadFile, inbuf, dev.in_len, 3000)
            raw = inbuf.raw[:n]
            print(f"READ {index} {n}B {raw[:12].hex(' ')} "
                  f"({(time.perf_counter()-t0)*1000:.2f} ms)", flush=True)
        except TimeoutError:
            print(f"READ {index} TIMEOUT after "
                  f"{(time.perf_counter()-t0)*1000:.2f} ms", flush=True)
            os._exit(4)

    os._exit(0)


if __name__ == "__main__":
    main()
