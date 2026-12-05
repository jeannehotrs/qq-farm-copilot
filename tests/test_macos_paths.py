"""macOS 数据目录与偏好存储测试。"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path


def test_default_user_app_dir_on_macos(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'platform', 'darwin')
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))

    import utils.app_paths as app_paths

    importlib.reload(app_paths)
    expected = tmp_path / 'Library' / 'Application Support' / 'QQFarmCopilot'
    assert app_paths.user_app_dir() == expected
    assert app_paths.instance_config_file('default') == (
        expected / 'instances' / 'default' / 'configs' / 'config.json'
    )


def test_macos_prefs_roundtrip(tmp_path, monkeypatch):
    import utils.macos_prefs as prefs

    target = tmp_path / 'preferences.json'
    monkeypatch.setattr(prefs, 'prefs_file', lambda: target)

    assert prefs.read_current_user_string('Software\\QQFarmCopilot', 'user_app_dir') is None
    assert prefs.write_current_user_string('Software\\QQFarmCopilot', 'user_app_dir', str(tmp_path / 'data'))
    assert prefs.read_current_user_string('Software\\QQFarmCopilot', 'user_app_dir') == str(tmp_path / 'data')

    assert prefs.write_current_user_string('Software\\QQFarmCopilot', 'pending', '')
    assert prefs.read_current_user_string('Software\\QQFarmCopilot', 'pending') is None
