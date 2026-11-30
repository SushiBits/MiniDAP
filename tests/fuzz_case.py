#!/usr/bin/env python3
"""Send one CMSIS-DAP boundary case to a probe with its target disconnected.

HID reports are padded to the report size, so omitted bytes are zeroes on the
wire, not genuinely truncated requests. Some cases may wedge the probe.
"""
import argparse
import json
import os
import time

def pkt(*values):
    return list(values)


CASES = {
    # SWD transfer count / length boundaries
    "swd_block_read_15": ("swd", [pkt(0x06, 0x00, 0x0F, 0x00, 0x0F)]),
    "swd_block_read_16": ("swd", [pkt(0x06, 0x00, 0x10, 0x00, 0x0F)]),
    "swd_block_read_32": ("swd", [pkt(0x06, 0x00, 0x20, 0x00, 0x0F)]),
    "swd_block_read_255": ("swd", [pkt(0x06, 0x00, 0xFF, 0x00, 0x0F)]),
    "swd_block_read_256": ("swd", [pkt(0x06, 0x00, 0x00, 0x01, 0x0F)]),
    "swd_block_read_1024": ("swd", [pkt(0x06, 0x00, 0x00, 0x04, 0x0F)]),
    "swd_block_read_4096": ("swd", [pkt(0x06, 0x00, 0x00, 0x10, 0x0F)]),
    "swd_block_read_65535": ("swd", [pkt(0x06, 0x00, 0xFF, 0xFF, 0x0F)]),
    "swd_block_write_256_nodata": ("swd", [pkt(0x06, 0x00, 0x00, 0x01, 0x0D)]),
    "swd_block_write_1024_nodata": ("swd", [pkt(0x06, 0x00, 0x00, 0x04, 0x0D)]),
    "swd_block_write_16_short": ("swd", [pkt(0x06, 0x00, 0x10, 0x00, 0x0D) + list(range(59))]),
    "swd_block_write_255_short": ("swd", [pkt(0x06, 0x00, 0xFF, 0x00, 0x0D) + list(range(32))]),
    "swd_block_write_65535_nodata": ("swd", [pkt(0x06, 0x00, 0xFF, 0xFF, 0x0D)]),
    "swd_tfr_zero_count": ("swd", [pkt(0x05, 0x00, 0x00)]),
    "swd_tfr_255_noreq": ("swd", [pkt(0x05, 0x00, 0xFF)]),
    "swd_tfr_255_onereq": ("swd", [pkt(0x05, 0x00, 0xFF, 0x02)]),
    "swd_tfr_write_nodata": ("swd", [pkt(0x05, 0x00, 0x01, 0x01)]),
    "swd_tfr_16_reads": ("swd", [pkt(0x05, 0x00, 0x10) + [0x02] * 16]),
    "swd_tfr_20_reads": ("swd", [pkt(0x05, 0x00, 0x14) + [0x02] * 20]),
    # SWJ sequences
    "swd_swjseq_len0_nodata": ("swd", [pkt(0x12, 0x00)]),
    "swd_swjseq_len1_nodata": ("swd", [pkt(0x12, 0x01)]),
    "swd_swjseq_len255_short": ("swd", [pkt(0x12, 0xFF, 0xFF)]),
    "swd_swdseq_zero": ("swd", [pkt(0x1D, 0x00)]),
    "swd_swdseq_bad": ("swd", [pkt(0x1D, 0x01, 0xFF)]),
    "swd_swdseq_255_din64": ("swd", [pkt(0x1D, 0xFF) + [0x80] * 31]),
    "jtag_seq_255_tdo8": ("jtag", [pkt(0x14, 0xFF) + [0x88] * 31 + [0x00] * 31]),
    # General commands that may block
    "swd_delay_65535": ("swd", [pkt(0x09, 0xFF, 0xFF)]),
    "swd_pins_delay_100ms": ("swd", [pkt(0x10, 0x00, 0xFF, 0x10, 0x27, 0x00, 0x00)]),
    "swd_pins_wait_3s": ("swd", [pkt(0x10, 0x00, 0x00, 0xC0, 0xC6, 0x2D, 0x00)]),
    "swd_pins_wait_max": ("swd", [pkt(0x10, 0x00, 0x00, 0xFF, 0xFF, 0xFF, 0xFF)]),
    "swd_clock_zero": ("swd", [pkt(0x11, 0, 0, 0, 0)]),
    "swd_clock_huge": ("swd", [pkt(0x11, 0xFF, 0xFF, 0xFF, 0xFF)]),
    "swd_connect_invalid": ("swd", [pkt(0x02, 0xFF)]),
    "swd_exec_255_nodata": ("swd", [pkt(0x7F, 0xFF)]),
    "swd_exec_bad": ("swd", [pkt(0x7F, 0x01, 0x00, 0x01)]),
    "swd_queue_bad": ("swd", [pkt(0x7E, 0x01, 0x00, 0x01)]),
    "swd_reset_target": ("swd", [pkt(0x0A)]),
    "swd_clock_zero_transfer": ("swd", [pkt(0x11, 0, 0, 0, 0), pkt(0x05, 0x00, 0x01, 0x02)]),
    # JTAG
    "jtag_cfg_zero": ("jtag", [pkt(0x15, 0x00)]),
    "jtag_cfg_255_short": ("jtag", [pkt(0x15, 0xFF, 0x04)]),
    "jtag_idcode_index255": ("jtag", [pkt(0x16, 0xFF)]),
    "jtag_seq_zero": ("jtag", [pkt(0x14, 0x00)]),
    "jtag_seq_255_nodata": ("jtag", [pkt(0x14, 0xFF)]),
    "jtag_seq_255_ones": ("jtag", [pkt(0x14, 0xFF) + [0xFF] * 32]),
    "jtag_seq_bad_len": ("jtag", [pkt(0x14, 0x01, 0xFF)]),
    "jtag_seq_256bits": ("jtag", [pkt(0x14, 0x01, 0x00) + [0xA5] * 32]),
    "jtag_block_read_16": ("jtag", [pkt(0x06, 0x00, 0x10, 0x00, 0x02)]),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True, choices=sorted(CASES))
    ap.add_argument("--timeout-ms", type=int, default=5000)
    ap.add_argument("--target-disconnected", action="store_true",
                    help="confirm that the probe is not connected to a target")
    args = ap.parse_args()
    if not args.target_disconnected:
        ap.error("disconnect the target and pass --target-disconnected")
    if args.timeout_ms <= 0:
        ap.error("--timeout-ms must be positive")
    from dap_lab import DapLab

    mode, packets = CASES[args.case]
    result = {"case": args.case, "mode": mode, "packets": [], "ok": False}
    print(f"BEGIN {args.case} mode={mode}", flush=True)
    try:
        lab = DapLab(timeout_ms=args.timeout_ms)
    except Exception as exc:
        result["error"] = f"open: {type(exc).__name__}: {exc}"
        print(json.dumps(result), flush=True)
        os._exit(4)

    try:
        if mode == "swd":
            if lab.connect(1) != 1:
                raise RuntimeError("SWD connection failed")
        else:
            if lab.connect(2) != 2 or lab.jtag_configure([4, 5]) != 0:
                raise RuntimeError("JTAG configuration failed")
        for packet in packets:
            print(f" TX {bytes(packet).hex(' ')}", flush=True)
            t0 = time.perf_counter()
            resp, elapsed = lab.raw(packet, timeout_ms=args.timeout_ms)
            if not resp or resp[0] != packet[0]:
                raise RuntimeError(f"unexpected response to command {packet[0]:#04x}: {resp.hex(' ')}")
            result["packets"].append({
                "request": bytes(packet).hex(" "),
                "response": resp.hex(" "),
                "elapsed_ms": round(elapsed, 3),
            })
            print(f" RX {resp.hex(' ')} ({elapsed:.1f} ms)", flush=True)
        result["ok"] = True
        result["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 3)
        print(json.dumps(result), flush=True)
        os._exit(0)
    except TimeoutError as exc:
        result["timeout"] = True
        result["error"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(result), flush=True)
        os._exit(3)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(result), flush=True)
        os._exit(2)


if __name__ == "__main__":
    main()
