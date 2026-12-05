"""屏幕捕获平台分发器。

Windows 使用 mss + PrintWindow，macOS 使用 mss + CGWindowListCreateImage。
"""

from __future__ import annotations

import sys

if sys.platform == 'win32':
    from core.platform.windows.screen_capture import ScreenCapture  # noqa: F401
else:
    from core.platform.macos.screen_capture import ScreenCapture  # noqa: F401

__all__ = ['ScreenCapture']
