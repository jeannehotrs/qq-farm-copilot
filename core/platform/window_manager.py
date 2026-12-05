"""窗口管理器平台分发器。

Windows 使用 Win32 API 实现，macOS 使用 Quartz / AppleScript 实现。
对外接口保持完全一致，调用方无需关心运行平台。
"""

from __future__ import annotations

import sys

if sys.platform == 'win32':
    from core.platform.windows.window_manager import (  # noqa: F401
        DisplayInfo,
        WindowInfo,
        WindowManager,
    )
else:
    from core.platform.macos.window_manager import (  # noqa: F401
        DisplayInfo,
        WindowInfo,
        WindowManager,
    )

__all__ = ['WindowInfo', 'DisplayInfo', 'WindowManager']
