"""macOS 微信鼠标占用防护：Windows DLL hook 的安全空实现。

Windows 版通过注入 m.dll 修改微信窗口过程来防止鼠标被占用。
macOS 没有等价的用户态 hook 能力，因此提供 no-op 实现，
保证上层代码无需平台分支即可正常调用。
"""

from __future__ import annotations

from loguru import logger


class WeChatMouseGuard:
    """macOS 空实现，接口与 Windows 版保持一致。"""

    def __init__(self, *args, **kwargs):
        _ = (args, kwargs)
        self._hwnd: int | None = None
        self._logger = logger

    @property
    def hwnd(self) -> int | None:
        return self._hwnd

    def is_active(self) -> bool:
        return False

    def apply(self, hwnd: int | None, *args, **kwargs) -> bool:
        """macOS 不支持 DLL hook，返回 False 表示未生效。"""
        _ = (args, kwargs)
        self._hwnd = int(hwnd or 0) or None
        return False

    def restore(self, hwnd: int | None = None, *args, **kwargs) -> bool:
        _ = (hwnd, args, kwargs)
        self._hwnd = None
        return True

    def restore_all(self) -> None:
        self._hwnd = None

    def __enter__(self) -> 'WeChatMouseGuard':
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.restore()

    def __del__(self):
        try:
            self.restore()
        except Exception:
            pass
