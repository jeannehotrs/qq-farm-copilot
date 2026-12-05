"""跨平台「用系统默认方式打开路径」。"""

from __future__ import annotations

import os
import subprocess
import sys


def open_path(path: str) -> bool:
    """打开文件/目录/应用。Windows 用 startfile，macOS 用 open，Linux 用 xdg-open。"""
    target = str(path or '').strip()
    if not target:
        return False
    try:
        if sys.platform == 'win32':
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == 'darwin':
            subprocess.run(['open', target], check=False, capture_output=True, timeout=10)
        else:
            subprocess.run(['xdg-open', target], check=False, capture_output=True, timeout=10)
        return True
    except Exception:
        return False
