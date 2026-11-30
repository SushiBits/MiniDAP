#!/usr/bin/env python3
"""CMSIS-DAP protocol laboratory for MiniDAP.

This keeps a single HID session open, implements the wire protocol directly,
and exposes helpers used by the stress scripts.  It deliberately avoids any
VID/PID match: dap_hid selects the adapter by HID product string.
"""
import sys
import time

import dap_hid

ACK_OK = 1
ACK_WAIT = 2
ACK_FAULT = 4
ACK_NO_ACK = 7

CSW_32BIT_INC = 0x23000052


class DapError(RuntimeError):
    def __init__(self, message, response=None):
        super().__init__(message)
        self.response = response


class DapTimeout(TimeoutError):
    pass


def bits_from_int(value, count):
    return [(value >> i) & 1 for i in range(count)]


def pack_bits(bits):
    data = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        if bit:
            data[i // 8] |= 1 << (i % 8)
    return bytes(data)


class DapLab:
    def __init__(self, timeout_ms=2000):
        self.dev = dap_hid.DapHid.open_first()
        self.timeout_ms = timeout_ms
        self.connected = None

    def close(self):
        try:
            if self.connected:
                self.disconnect()
        finally:
            self.dev.close()

    # ---- raw transport -------------------------------------------------
    def raw(self, data, timeout_ms=None):
        t0 = time.perf_counter()
        try:
            resp = self.dev.xfer(bytes(data), timeout_ms or self.timeout_ms)
        except TimeoutError as exc:
            elapsed = (time.perf_counter() - t0) * 1000
            raise DapTimeout(
                f"no HID response after {elapsed:.1f} ms for "
                f"{bytes(data).hex(' ')}"
            ) from exc
        elapsed = (time.perf_counter() - t0) * 1000
        return resp, elapsed

    def cmd(self, data, timeout_ms=None):
        resp, elapsed = self.raw(data, timeout_ms)
        if not resp:
            raise DapError("empty response", resp)
        if resp[0] != (bytes(data)[0] if data else 0):
            raise DapError(
                f"response command {resp[0]:#04x} does not echo "
                f"request {bytes(data)[0]:#04x}",
                resp,
            )
        return resp, elapsed

    # ---- general commands ---------------------------------------------
    def info(self, info_id):
        resp, _ = self.cmd([0x00, info_id])
        length = resp[1]
        return resp[2:2 + length]

    def connect(self, mode):
        resp, _ = self.cmd([0x02, mode])
        self.connected = resp[1]
        return resp[1]

    def disconnect(self):
        resp, _ = self.cmd([0x03])
        self.connected = None
        return resp[1]

    def transfer_configure(self, idle=0, wait_retry=1000, match_retry=0):
        resp, _ = self.cmd([
            0x04,
            idle & 0xFF,
            wait_retry & 0xFF, (wait_retry >> 8) & 0xFF,
            match_retry & 0xFF, (match_retry >> 8) & 0xFF,
        ])
        if resp[1] != 0:
            raise DapError(f"transfer configure status {resp[1]}", resp)
        return resp[1]

    def clock(self, hz):
        hz = int(hz)
        resp, _ = self.cmd([
            0x11,
            hz & 0xFF, (hz >> 8) & 0xFF, (hz >> 16) & 0xFF, (hz >> 24) & 0xFF,
        ])
        return resp[1]

    def delay(self, microseconds):
        us = int(microseconds)
        resp, _ = self.cmd([0x09, us & 0xFF, (us >> 8) & 0xFF])
        return resp[1]

    def reset_target(self, timeout_ms=None):
        # The command returns only after the adapter's reset sequence.
        resp, elapsed = self.cmd([0x0A], timeout_ms)
        return resp[1], elapsed

    def pins(self, values, select, wait_us=0):
        resp, _ = self.cmd([
            0x10, values & 0xFF, select & 0xFF,
            wait_us & 0xFF, (wait_us >> 8) & 0xFF,
            (wait_us >> 16) & 0xFF, (wait_us >> 24) & 0xFF,
        ])
        return resp[1]

    # ---- SWD/JTAG sequences -------------------------------------------
    def swj_sequence(self, bits):
        bits = list(bits)
        n = len(bits)
        if not 0 < n <= 256:
            raise ValueError("SWJ sequence must be 1..256 bits")
        resp, _ = self.cmd([0x12, 0 if n == 256 else n] + list(pack_bits(bits)))
        return resp[1]

    def jtag_sequence(self, sequences):
        """sequences: list of (bit_count, tms, tdo, data_bits_or_int)."""
        cmd = [0x14, len(sequences)]
        payload = bytearray()
        for bit_count, tms, tdo, data in sequences:
            if bit_count == 0:
                bit_count = 64
            info = (bit_count & 0x3F)
            if tms:
                info |= 0x40
            if tdo:
                info |= 0x80
            cmd.append(info)
            bits = data if isinstance(data, (list, tuple)) else bits_from_int(data, bit_count)
            payload.extend(pack_bits(bits))
        cmd.extend(payload)
        resp, _ = self.cmd(cmd)
        return resp

    def jtag_configure(self, irlens):
        resp, _ = self.cmd([0x15, len(irlens)] + [x & 0xFF for x in irlens])
        return resp[1]

    def jtag_idcode(self, index=0):
        resp, _ = self.cmd([0x16, index])
        if len(resp) < 6:
            raise DapError("short JTAG IDCODE response", resp)
        return resp[1], int.from_bytes(resp[2:6], "little")

    def swd_sequence(self, sequences):
        """sequences: list of (sequence_info, data_bits_or_int)."""
        cmd = [0x1D, len(sequences)]
        payload = bytearray()
        for info, data in sequences:
            cmd.append(info & 0xFF)
            count = info & 0x3F
            if count == 0:
                count = 64
            bits = data if isinstance(data, (list, tuple)) else bits_from_int(data, count)
            payload.extend(pack_bits(bits))
        cmd.extend(payload)
        resp, _ = self.cmd(cmd)
        return resp

    def swd_connect(self):
        self.connect(1)
        # Standard JTAG-to-SWD switch: >=50 ones, 0xE79E, >=50 ones, idle low.
        self.swj_sequence([1] * 56)
        self.swj_sequence(bits_from_int(0xE79E, 16))
        self.swj_sequence([1] * 56)
        self.swj_sequence([0] * 8)
        return self.dpidr()

    def jtag_connect(self):
        self.connect(2)
        return self

    # ---- DAP transfers -------------------------------------------------
    def transfer(self, requests, write_data=None, timeout_ms=None):
        """Issue DAP_Transfer.  Returns (count, status, read_words)."""
        requests = list(requests)
        if not 1 <= len(requests) <= 255:
            raise ValueError("transfer count must be 1..255")
        cmd = [0x05, 0x00, len(requests)] + requests
        if write_data:
            for value in write_data:
                cmd.extend(int(value).to_bytes(4, "little"))
        resp, elapsed = self.cmd(cmd, timeout_ms)
        count = resp[1]
        if count == 0:
            raise DapError(f"transfer did not execute, status {resp[2]:#x}", resp)
        status = resp[2]
        reads = []
        pos = 3
        for req in requests[:count]:
            if req & 0x02:
                if pos + 4 > len(resp):
                    raise DapError("truncated transfer response", resp)
                reads.append(int.from_bytes(resp[pos:pos + 4], "little"))
                pos += 4
        return count, status, reads, elapsed

    def block_read(self, count, request=0x0F, timeout_ms=None):
        cmd = [0x06, 0x00, count & 0xFF, (count >> 8) & 0xFF, request]
        resp, elapsed = self.cmd(cmd, timeout_ms)
        got = resp[1] | (resp[2] << 8)
        status = resp[3]
        data = bytes(resp[4:4 + got * 4])
        return status, got, data, elapsed

    def block_write(self, data, request=0x0D, count=None, timeout_ms=None):
        data = bytes(data)
        if count is None:
            count = len(data) // 4
        cmd = [0x06, 0x00, count & 0xFF, (count >> 8) & 0xFF, request] + list(data)
        resp, elapsed = self.cmd(cmd, timeout_ms)
        return resp[3], resp[1] | (resp[2] << 8), elapsed

    # ---- SWD memory helpers -------------------------------------------
    def dpidr(self):
        count, status, reads, _ = self.transfer([0x02])
        if status & 0x07 != ACK_OK or not reads:
            raise DapError(f"DPIDR read failed status {status:#x}", reads)
        return reads[0]

    def swd_select_ap(self, apsel=0):
        self.transfer([0x08], [apsel & 0xFFFFFFFF])

    def ap_write_csw(self, value=CSW_32BIT_INC):
        count, status, reads, _ = self.transfer([0x01], [value])
        if status & 0x07 != ACK_OK:
            raise DapError(f"CSW write failed status {status:#x}")

    def ap_write_tar(self, address):
        count, status, reads, _ = self.transfer([0x05], [address])
        if status & 0x07 != ACK_OK:
            raise DapError(f"TAR write failed status {status:#x}")

    def ap_read_drw(self):
        count, status, reads, _ = self.transfer([0x0F])
        if status & 0x07 != ACK_OK or not reads:
            raise DapError(f"DRW read failed status {status:#x}")
        return reads[0]

    def ap_write_drw(self, value):
        count, status, reads, _ = self.transfer([0x0D], [value])
        if status & 0x07 != ACK_OK:
            raise DapError(f"DRW write failed status {status:#x}")

    def setup_ahb(self):
        self.swd_select_ap(0)
        self.ap_write_csw()

    def read_mem32(self, address, count=1):
        self.setup_ahb()
        self.ap_write_tar(address)
        if count == 1:
            return self.ap_read_drw()
        status, got, data, _ = self.block_read(count)
        if status & 0x07 != ACK_OK:
            raise DapError(f"block read failed status {status:#x}")
        return data
