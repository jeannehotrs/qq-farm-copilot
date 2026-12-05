"""键盘输入工具（跨平台）。

Windows 使用 keybd_event，macOS 使用 Quartz CGEvent。
"""

from __future__ import annotations

import ctypes
import sys
import time

VK_ESCAPE = 0x1B
KEYEVENTF_KEYUP = 0x0002


def press_escape(*, hold_seconds: float = 0.02) -> bool:
    """发送一次 ESC 按键。"""
    if sys.platform == 'darwin':
        try:
            from core.platform.macos import quartz_bridge

            ok = quartz_bridge.post_escape()
            if ok and float(hold_seconds) > 0:
                time.sleep(float(hold_seconds))
            return ok
        except Exception:
            return False

    try:
        user32 = ctypes.windll.user32
        user32.keybd_event(int(VK_ESCAPE), 0, 0, 0)
        if float(hold_seconds) > 0:
            time.sleep(float(hold_seconds))
        user32.keybd_event(int(VK_ESCAPE), 0, int(KEYEVENTF_KEYUP), 0)
        return True
    except Exception:
        return False
