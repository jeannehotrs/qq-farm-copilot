"""用户级键值存储平台分发器。

Windows 使用 HKCU 注册表；macOS 使用 ~/Library/Application Support/
QQFarmCopilot/preferences.json。两者对外接口完全一致。
"""

from __future__ import annotations

import sys

if sys.platform == 'win32':
    from utils._win_registry_win32 import (  # noqa: F401
        read_current_user_string,
        write_current_user_string,
    )
else:
    from utils.macos_prefs import (  # noqa: F401
        read_current_user_string,
        write_current_user_string,
    )

__all__ = ['read_current_user_string', 'write_current_user_string']
