"""跨平台快捷键注册。

Windows：keyboard 模块注册全局热键（F9 暂停 / F10 停止）。
macOS：Qt QShortcut 注册窗口级快捷键（无需辅助功能权限，应用获得焦点时生效）。
"""

from __future__ import annotations

import sys
from typing import Callable


class AppHotkeys:
    """管理应用热键的注册与释放。"""

    def __init__(self, window):
        self._window = window
        self._shortcuts: list = []
        self._keyboard = None

    def register(self, bindings: dict[str, Callable[[], None]]) -> None:
        """注册热键，键名使用 'F9' / 'F10' 形式。"""
        if sys.platform == 'win32':
            try:
                import keyboard  # type: ignore

                self._keyboard = keyboard
                for key, callback in bindings.items():
                    keyboard.add_hotkey(key, callback)
            except Exception:
                self._keyboard = None
            return

        try:
            from PyQt6.QtCore import Qt
            from PyQt6.QtGui import QKeySequence, QShortcut

            for key, callback in bindings.items():
                shortcut = QShortcut(QKeySequence(key), self._window)
                shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
                shortcut.activated.connect(callback)
                self._shortcuts.append(shortcut)
        except Exception:
            self._shortcuts = []

    def unregister(self) -> None:
        """释放已注册热键。"""
        if self._keyboard is not None:
            try:
                self._keyboard.unhook_all_hotkeys()
                self._keyboard.unhook_all()
            except Exception:
                pass
            self._keyboard = None

        for shortcut in self._shortcuts:
            try:
                shortcut.setEnabled(False)
                shortcut.deleteLater()
            except Exception:
                pass
        self._shortcuts = []
