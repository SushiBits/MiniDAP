#!/usr/bin/env python3
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dap_hid as d

print("start", flush=True)
dev = d.DapHid.open_first()
print(f"opened in={dev.in_len} out={dev.out_len}", flush=True)
payload = bytes([0, 0, 1]).ljust(dev.out_len, b"\0")
buf = d.ctypes.create_string_buffer(payload, len(payload))
print("write begin", flush=True)
n = dev._io(d.kernel32.WriteFile, buf, len(payload), 3000)
print(f"write done {n}", flush=True)
inbuf = d.ctypes.create_string_buffer(dev.in_len)
print("read begin", flush=True)
n = dev._io(d.kernel32.ReadFile, inbuf, dev.in_len, 3000)
print(f"read done {n} {inbuf.raw[:8].hex(' ')}", flush=True)
os._exit(0)
