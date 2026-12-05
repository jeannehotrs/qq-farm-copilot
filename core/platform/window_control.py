"""跨平台窗口存活检查与关闭。"""

from __future__ import annotations

import ctypes
import sys


def is_window_alive(hwnd: int) -> bool:
    """判断窗口句柄（Windows HWND / macOS CGWindowID）是否仍然有效。"""
    target = int(hwnd or 0)
    if target <= 0:
        return False
    if sys.platform == 'win32':
        try:
            return bool(ctypes.windll.user32.IsWindow(target))
        except Exception:
            return False

    from core.platform.macos import quartz_bridge

    return any(item['id'] == target for item in quartz_bridge.list_onscreen_windows())


def close_window(hwnd: int) -> bool:
    """关闭窗口（Windows: WM_CLOSE；macOS: 终止所属进程）。"""
    target = int(hwnd or 0)
    if target <= 0:
        return True
    if sys.platform == 'win32':
        try:
            ctypes.windll.user32.PostMessageW(target, 0x0010, 0, 0)  # WM_CLOSE
            return True
        except Exception:
            return False

    from core.platform.macos import quartz_bridge

    return quartz_bridge.close_window(target)
