#!/usr/bin/env python3
"""Test whether DAP_SWJ_Clock(0) can be undone by setting a valid clock
before any transfer.  This is a diagnostic for the divide-by-zero path."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dap_lab import DapLab

if __name__ == "__main__":
    lab = DapLab(timeout_ms=3000)
    print("connect", flush=True)
    print("dpidr", hex(lab.swd_connect()), flush=True)
    print("clock0_status", lab.clock(0), flush=True)
    print("restore_status", lab.clock(1000), flush=True)
    print("dpidr_after", hex(lab.dpidr()), flush=True)
    os._exit(0)
