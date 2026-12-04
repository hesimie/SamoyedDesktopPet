import ctypes
import sys
from ctypes import wintypes


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("monitor", wintypes.RECT),
        ("work", wintypes.RECT), ("flags", wintypes.DWORD),
    ]


def foreground_is_fullscreen(pet_hwnd: int) -> bool:
    if sys.platform != "win32":
        return False

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd in (pet_hwnd, user32.GetDesktopWindow(), user32.GetShellWindow()):
        return False
    if user32.IsIconic(hwnd):
        return False

    ws_caption = 0x00C00000
    style = user32.GetWindowLongW(hwnd, -16)
    if user32.IsZoomed(hwnd) and style & ws_caption == ws_caption:
        return False

    monitor_from_window = user32.MonitorFromWindow
    monitor_from_window.argtypes = [wintypes.HWND, wintypes.DWORD]
    monitor_from_window.restype = wintypes.HMONITOR
    monitor = monitor_from_window(hwnd, 2)
    if not monitor or monitor != monitor_from_window(pet_hwnd, 2):
        return False
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    get_monitor_info = user32.GetMonitorInfoW
    get_monitor_info.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
    get_monitor_info.restype = wintypes.BOOL
    if not get_monitor_info(monitor, ctypes.byref(info)):
        return False

    rect = wintypes.RECT()
    # DWM removes invisible resize borders. Both DWM and monitor bounds use physical pixels.
    frame_bounds = ctypes.windll.dwmapi.DwmGetWindowAttribute
    frame_bounds.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    if frame_bounds(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
    return all(
        abs(getattr(rect, edge) - getattr(info.monitor, edge)) <= 2
        for edge in ("left", "top", "right", "bottom")
    )
