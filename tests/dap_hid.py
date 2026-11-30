#!/usr/bin/env python3
"""Direct CMSIS-DAP HID client used to test adapter firmware.

No VID/PID is hard-coded: the adapter is selected by its HID product string.
Uses only ctypes and Windows system DLLs.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import json
import sys
import time

hid = ctypes.WinDLL("hid.dll", use_last_error=True)
setupapi = ctypes.WinDLL("setupapi.dll", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)

DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x01
FILE_SHARE_WRITE = 0x02
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wt.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("DevicePath", ctypes.c_wchar * 1),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wt.ULONG),
        ("VendorID", wt.USHORT),
        ("ProductID", wt.USHORT),
        ("VersionNumber", wt.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wt.USHORT),
        ("UsagePage", wt.USHORT),
        ("InputReportByteLength", wt.USHORT),
        ("OutputReportByteLength", wt.USHORT),
        ("FeatureReportByteLength", wt.USHORT),
        ("Reserved", wt.USHORT * 17),
        ("NumberLinkCollectionNodes", wt.USHORT),
        ("NumberInputButtonCaps", wt.USHORT),
        ("NumberInputValueCaps", wt.USHORT),
        ("NumberInputDataIndices", wt.USHORT),
        ("NumberOutputButtonCaps", wt.USHORT),
        ("NumberOutputValueCaps", wt.USHORT),
        ("NumberOutputDataIndices", wt.USHORT),
        ("NumberFeatureButtonCaps", wt.USHORT),
        ("NumberFeatureValueCaps", wt.USHORT),
        ("NumberFeatureDataIndices", wt.USHORT),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wt.DWORD),
        ("OffsetHigh", wt.DWORD),
        ("hEvent", wt.HANDLE),
    ]


setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
setupapi.SetupDiEnumDeviceInterfaces.restype = wt.BOOL
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(GUID),
    wt.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.c_void_p,
]
setupapi.SetupDiDestroyDeviceInfoList.restype = wt.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

hid.HidD_GetHidGuid.restype = None
hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetAttributes.restype = wt.BOOL
hid.HidD_GetAttributes.argtypes = [wt.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetProductString.restype = wt.BOOL
hid.HidD_GetProductString.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetManufacturerString.restype = wt.BOOL
hid.HidD_GetManufacturerString.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetSerialNumberString.restype = wt.BOOL
hid.HidD_GetSerialNumberString.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.ULONG]
hid.HidD_GetPreparsedData.restype = wt.BOOL
hid.HidD_GetPreparsedData.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_FreePreparsedData.restype = wt.BOOL
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidP_GetCaps.restype = wt.BOOL
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]

kernel32.CreateFileW.restype = wt.HANDLE
kernel32.CreateFileW.argtypes = [
    wt.LPCWSTR,
    wt.DWORD,
    wt.DWORD,
    ctypes.c_void_p,
    wt.DWORD,
    wt.DWORD,
    wt.HANDLE,
]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CreateEventW.restype = wt.HANDLE
kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
kernel32.WaitForSingleObject.restype = wt.DWORD
kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
kernel32.GetOverlappedResult.restype = wt.BOOL
kernel32.GetOverlappedResult.argtypes = [
    wt.HANDLE,
    ctypes.POINTER(OVERLAPPED),
    ctypes.POINTER(wt.DWORD),
    wt.BOOL,
]
kernel32.CancelIoEx.restype = wt.BOOL
kernel32.CancelIoEx.argtypes = [wt.HANDLE, ctypes.POINTER(OVERLAPPED)]
kernel32.WriteFile.restype = wt.BOOL
kernel32.WriteFile.argtypes = [
    wt.HANDLE,
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.POINTER(OVERLAPPED),
]
kernel32.ReadFile.restype = wt.BOOL
kernel32.ReadFile.argtypes = [
    wt.HANDLE,
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.POINTER(OVERLAPPED),
]


def _wide_string(getter, handle):
    buf = ctypes.create_unicode_buffer(256)
    if getter(handle, buf, ctypes.sizeof(buf)):
        return buf.value
    return ""


def enumerate_cmsis_dap(include_all=False):
    """Return a list of matching HID paths and metadata."""
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    info = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if info == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())

    found = []
    try:
        index = 0
        while True:
            did = SP_DEVICE_INTERFACE_DATA()
            did.cbSize = ctypes.sizeof(did)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                info, None, ctypes.byref(guid), index, ctypes.byref(did)
            ):
                break
            index += 1
            required = wt.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                info, ctypes.byref(did), None, 0, ctypes.byref(required), None
            )
            if required.value == 0:
                continue
            buf = ctypes.create_string_buffer(required.value)
            detail = ctypes.cast(
                buf, ctypes.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W)
            )
            # cbSize is 8 on 64-bit Windows, 6 on 32-bit Windows.
            detail.contents.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                info,
                ctypes.byref(did),
                buf,
                required.value,
                ctypes.byref(required),
                None,
            ):
                continue
            path = ctypes.cast(
                ctypes.addressof(buf) + SP_DEVICE_INTERFACE_DETAIL_DATA_W.DevicePath.offset,
                ctypes.c_wchar_p,
            ).value
            h = kernel32.CreateFileW(
                path,
                GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE,
                None,
                OPEN_EXISTING,
                0,
                None,
            )
            if h == wt.HANDLE(-1).value:
                continue
            try:
                attrs = HIDD_ATTRIBUTES()
                attrs.Size = ctypes.sizeof(attrs)
                product = ""
                manufacturer = ""
                if hid.HidD_GetAttributes(h, ctypes.byref(attrs)):
                    product = _wide_string(hid.HidD_GetProductString, h)
                    manufacturer = _wide_string(hid.HidD_GetManufacturerString, h)
                if include_all or "CMSIS-DAP" in product.upper() or "DAP" in product.upper():
                    found.append(
                        {
                            "path": path,
                            "vendor_id": f"0x{attrs.VendorID:04x}",
                            "product_id": f"0x{attrs.ProductID:04x}",
                            "version": f"0x{attrs.VersionNumber:04x}",
                            "product": product,
                            "manufacturer": manufacturer,
                        }
                    )
            finally:
                kernel32.CloseHandle(h)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info)
    return found


class DapHid:
    def __init__(self, path, in_len, out_len):
        self.path = path
        self.in_len = in_len
        self.out_len = out_len
        self.handle = kernel32.CreateFileW(
            path,
            GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            FILE_FLAG_OVERLAPPED,
            None,
        )
        if self.handle == wt.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())

    @classmethod
    def open_first(cls):
        devices = enumerate_cmsis_dap()
        if not devices:
            raise RuntimeError("no CMSIS-DAP HID device found")
        last_error = None
        for d in devices:
            h = kernel32.CreateFileW(
                d["path"],
                GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE,
                None,
                OPEN_EXISTING,
                FILE_FLAG_OVERLAPPED,
                None,
            )
            if h == wt.HANDLE(-1).value:
                last_error = ctypes.WinError(ctypes.get_last_error())
                continue
            try:
                preparsed = ctypes.c_void_p()
                if not hid.HidD_GetPreparsedData(h, ctypes.byref(preparsed)):
                    continue
                caps = HIDP_CAPS()
                try:
                    if not hid.HidP_GetCaps(preparsed, ctypes.byref(caps)):
                        continue
                finally:
                    hid.HidD_FreePreparsedData(preparsed)
                if caps.UsagePage != 0xFF00:
                    # CMSIS-DAP HID is normally vendor-defined; keep looking.
                    pass
                obj = cls.__new__(cls)
                obj.path = d["path"]
                obj.in_len = caps.InputReportByteLength
                obj.out_len = caps.OutputReportByteLength
                obj.handle = h
                obj.info = d
                obj.caps = caps
                return obj
            finally:
                if "obj" not in locals() or obj.handle != h:
                    kernel32.CloseHandle(h)
        raise RuntimeError(f"could not open CMSIS-DAP HID device: {last_error}")

    def close(self):
        if getattr(self, "handle", None):
            kernel32.CloseHandle(self.handle)
            self.handle = None

    def _io(self, func, buf, length, timeout_ms):
        event = kernel32.CreateEventW(None, True, False, None)
        ov = OVERLAPPED()
        ov.hEvent = event
        try:
            ok = func(self.handle, buf, length, None, ctypes.byref(ov))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    raise ctypes.WinError(err)
            rc = kernel32.WaitForSingleObject(event, timeout_ms)
            if rc == WAIT_OBJECT_0:
                got = wt.DWORD()
                if not kernel32.GetOverlappedResult(
                    self.handle, ctypes.byref(ov), ctypes.byref(got), False
                ):
                    raise ctypes.WinError(ctypes.get_last_error())
                return got.value
            if rc == WAIT_TIMEOUT:
                kernel32.CancelIoEx(self.handle, ctypes.byref(ov))
                kernel32.WaitForSingleObject(event, 1000)
                raise TimeoutError("HID transfer timed out")
            raise OSError(f"WaitForSingleObject returned {rc}")
        finally:
            kernel32.CloseHandle(event)

    def xfer(self, data, timeout_ms=2000):
        report_size = self.out_len - 1 if self.out_len >= 65 else self.out_len
        if len(data) > report_size:
            raise ValueError(f"request exceeds HID report size ({report_size} bytes)")
        if self.out_len >= 65:
            payload = bytes([0]) + bytes(data).ljust(self.out_len - 1, b"\x00")
        else:
            payload = bytes(data).ljust(self.out_len, b"\x00")
        out_buf = ctypes.create_string_buffer(payload, len(payload))
        self._io(kernel32.WriteFile, out_buf, len(payload), timeout_ms)

        in_buf = ctypes.create_string_buffer(self.in_len)
        n = self._io(kernel32.ReadFile, in_buf, self.in_len, timeout_ms)
        raw = in_buf.raw[:n]
        if raw and raw[0] == 0 and len(raw) > 1:
            raw = raw[1:]
        return raw


def hexbytes(s):
    return bytes(int(x, 0) for x in s)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_list = sub.add_parser("list")
    p_list.add_argument("--all", action="store_true")
    sub.add_parser("info")
    p = sub.add_parser("raw")
    p.add_argument("bytes", nargs="+")
    p.add_argument("--timeout", type=int, default=2000)
    args = ap.parse_args()

    if args.cmd == "list":
        print(json.dumps(enumerate_cmsis_dap(args.all), indent=2))
        return

    dev = DapHid.open_first()
    try:
        info = {
            "device": dev.info,
            "input_report_bytes": dev.in_len,
            "output_report_bytes": dev.out_len,
            "usage_page": f"0x{dev.caps.UsagePage:04x}",
            "usage": f"0x{dev.caps.Usage:04x}",
        }
        if args.cmd == "info":
            print(json.dumps(info, indent=2))
            return
        payload = hexbytes(args.bytes)
        t0 = time.perf_counter()
        try:
            resp = dev.xfer(payload, args.timeout)
            elapsed = (time.perf_counter() - t0) * 1000
            print(json.dumps({
                "request": payload.hex(" "),
                "response": resp.hex(" "),
                "response_len": len(resp),
                "elapsed_ms": round(elapsed, 3),
                "timeout": False,
            }, indent=2))
        except TimeoutError as exc:
            elapsed = (time.perf_counter() - t0) * 1000
            print(json.dumps({
                "request": payload.hex(" "),
                "response": None,
                "elapsed_ms": round(elapsed, 3),
                "timeout": True,
                "error": str(exc),
            }, indent=2))
    finally:
        dev.close()


if __name__ == "__main__":
    main()
