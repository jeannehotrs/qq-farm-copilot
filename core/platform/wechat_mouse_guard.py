"""微信鼠标占用防护平台分发器。

该能力依赖 Windows DLL hook，macOS 上提供安全的空实现。
"""

from __future__ import annotations

import sys

if sys.platform == 'win32':
    from core.platform.windows.wechat_mouse_guard import WeChatMouseGuard  # noqa: F401
else:
    from core.platform.macos.wechat_mouse_guard import WeChatMouseGuard  # noqa: F401

__all__ = ['WeChatMouseGuard']
