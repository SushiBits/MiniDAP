#!/usr/bin/env python3
"""Power-cycle the USB hub port feeding the DAP, using the documented
IOCTL_USB_HUB_CYCLE_PORT.  Must run elevated on Windows 8+.

The hub is selected from the parent instance ID of the DAP, not by the DAP's
VID/PID.  This is only a recovery helper; it is not part of the DAP tests.
"""
import ctypes
import ctypes.wintypes as wt
import sys

import dap_hid as d

HUB_GUID = d.GUID(
    0xF18A0E88,
    0xC30C,
    0x11D0,
    (ctypes.c_ubyte * 8)(0x88, 0x15, 0x00, 0xA0, 0xC9, 0x06, 0xBE, 0xD8),
)
DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x01
FILE_SHARE_WRITE = 0x02
OPEN_EXISTING = 3

setupapi = ctypes.WinDLL("setupapi.dll", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(d.GUID), wt.LPCWSTR, wt.HWND, wt.DWORD
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wt.BOOL
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(d.GUID),
    wt.DWORD,
    ctypes.POINTER(d.SP_DEVICE_INTERFACE_DATA),
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wt.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(d.SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    ctypes.c_void_p,
]
setupapi.SetupDiDestroyDeviceInfoList.restype = wt.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
kernel32.CreateFileW.restype = wt.HANDLE
kernel32.CreateFileW.argtypes = [
    wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
    wt.DWORD, wt.DWORD, wt.HANDLE,
]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.DeviceIoControl.restype = wt.BOOL
kernel32.DeviceIoControl.argtypes = [
    wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD,
    ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p,
]

IOCTL_USB_HUB_CYCLE_PORT = 0x00220444


def hub_paths():
    info = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(HUB_GUID), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if info == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    paths = []
    try:
        i = 0
        while True:
            did = d.SP_DEVICE_INTERFACE_DATA()
            did.cbSize = ctypes.sizeof(did)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                info, None, ctypes.byref(HUB_GUID), i, ctypes.byref(did)
            ):
                break
            i += 1
            required = wt.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                info, ctypes.byref(did), None, 0, ctypes.byref(required), None
            )
            if not required.value:
                continue
            buf = ctypes.create_string_buffer(required.value)
            detail = ctypes.cast(buf, ctypes.POINTER(d.SP_DEVICE_INTERFACE_DETAIL_DATA_W))
            detail.contents.cbSize = 8
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                info, ctypes.byref(did), buf, required.value, ctypes.byref(required), None
            ):
                continue
            path = ctypes.cast(
                ctypes.addressof(buf) + d.SP_DEVICE_INTERFACE_DETAIL_DATA_W.DevicePath.offset,
                ctypes.c_wchar_p,
            ).value
            paths.append(path)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info)
    return paths


def cycle(hub_path, port):
    handle = kernel32.CreateFileW(
        hub_path,
        GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    if handle == wt.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        params = (wt.ULONG * 2)(port, 0)
        returned = wt.DWORD()
        ok = kernel32.DeviceIoControl(
            handle,
            IOCTL_USB_HUB_CYCLE_PORT,
            ctypes.byref(params),
            ctypes.sizeof(params),
            ctypes.byref(params),
            ctypes.sizeof(params),
            ctypes.byref(returned),
            None,
        )
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
        return params[1]
    finally:
        kernel32.CloseHandle(handle)


def main():
    parent = sys.argv[1].lower()  # e.g. USB\VID_1A40&PID_0101\9&1f64e5da&2&7
    port = int(sys.argv[2])
    # Strip the USB\ prefix for matching against the hub interface path.
    needle = "#".join(parent.replace("usb\\", "").split("\\"))
    for path in hub_paths():
        print(path, flush=True)
        if needle in path.lower():
            print(f"cycling {path} port {port}", flush=True)
            status = cycle(path, port)
            print(f"cycle status returned {status}", flush=True)
            return
    raise SystemExit("matching parent hub not found")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import os
        import traceback
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "usb_cycle.log"), "w") as fh:
            fh.write(traceback.format_exc())
        raise
