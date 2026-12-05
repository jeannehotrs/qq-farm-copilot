"""点击/拖拽执行器平台分发器。

Windows 使用 SendMessage / mouse_event，macOS 使用 Quartz CGEvent。
"""

from __future__ import annotations

import sys

if sys.platform == 'win32':
    from core.platform.windows.action_executor import ActionExecutor  # noqa: F401
else:
    from core.platform.macos.action_executor import ActionExecutor  # noqa: F401

__all__ = ['ActionExecutor']
