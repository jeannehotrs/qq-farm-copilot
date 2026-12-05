"""macOS 用户偏好存储（替代 Windows HKCU 注册表）。

刻意不依赖 utils.app_paths，避免与 user_app_dir() 的覆盖配置产生循环依赖。
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

_APP_DIR_NAME = 'QQFarmCopilot'
_PREFS_FILENAME = 'preferences.json'


def prefs_file() -> Path:
    """返回偏好文件路径。"""
    return Path.home() / 'Library' / 'Application Support' / _APP_DIR_NAME / _PREFS_FILENAME


def _read_all() -> dict[str, Any]:
    path = prefs_file()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_all(data: dict[str, Any]) -> bool:
    path = prefs_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix='.prefs-', suffix='.tmp', dir=str(path.parent))
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
            os.replace(tmp_name, path)
        except Exception:
            if os.path.exists(tmp_name):
                os.remove(tmp_name)
            raise
        return True
    except Exception:
        return False


def _key(subkey: str, name: str) -> str:
    return f'{str(subkey or "").strip()}/{str(name or "").strip()}'


def read_current_user_string(subkey: str, name: str) -> str | None:
    """读取字符串值，不存在返回 None。"""
    try:
        value = _read_all().get(_key(subkey, name))
    except Exception:
        return None
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def write_current_user_string(subkey: str, name: str, value: str) -> bool:
    """写入字符串值。"""
    data = _read_all()
    data[_key(subkey, name)] = str(value)
    return _write_all(data)
