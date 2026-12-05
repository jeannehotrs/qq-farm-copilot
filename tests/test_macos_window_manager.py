"""macOS 窗口管理器逻辑测试（用 mock 替代 Quartz）。"""

from __future__ import annotations

import pytest

from core.platform.macos import quartz_bridge
from core.platform.macos.window_manager import WindowManager, _WorkArea

FAKE_WINDOWS = [
    {
        'id': 101,
        'title': 'QQ经典农场',
        'left': 10,
        'top': 20,
        'width': 540,
        'height': 960,
        'pid': 1001,
        'process_name': 'QQ',
        'layer': 0,
    },
    {
        'id': 202,
        'title': '微信经典农场',
        'left': 600,
        'top': 20,
        'width': 540,
        'height': 960,
        'pid': 2002,
        'process_name': 'WeChat',
        'layer': 0,
    },
    {
        'id': 303,
        'title': '访达',
        'left': 0,
        'top': 0,
        'width': 800,
        'height': 600,
        'pid': 3003,
        'process_name': 'Finder',
        'layer': 0,
    },
]


@pytest.fixture
def manager(monkeypatch, tmp_path):
    import core.platform.macos.window_manager as wm_module

    monkeypatch.setattr(wm_module, 'ensure_user_configs', lambda: tmp_path)
    monkeypatch.setattr(wm_module, 'resolve_config_file', lambda *a, **k: tmp_path / 'missing.json')
    monkeypatch.setattr(wm_module, 'load_config_json_object', lambda *a, **k: {})
    monkeypatch.setattr(quartz_bridge, 'list_onscreen_windows', lambda: list(FAKE_WINDOWS))
    return wm_module.WindowManager()


def test_list_windows_matches_keyword(manager):
    windows = manager.list_windows('QQ经典农场')
    assert len(windows) == 1
    assert windows[0].hwnd == 101
    assert windows[0].process_name == 'QQ'


def test_list_windows_fallback_to_farm_keyword(manager):
    windows = manager.list_windows('不存在的标题')
    assert {item.hwnd for item in windows} == {101, 202}


def test_find_window_auto_by_platform(manager):
    info = manager.find_window('农场', select_rule='auto', platform='wechat')
    assert info is not None
    assert info.hwnd == 202
    assert manager.get_window_handle() == 202
    assert manager.get_window_rect() == (600, 20, 540, 960)


def test_find_window_index_rule(manager):
    # index:1 表示匹配列表中的第 2 个窗口（0 基）
    info = manager.find_window('农场', select_rule='index:1')
    assert info is not None
    assert info.hwnd == 202


def test_matches_platform_supports_macos_process_names():
    assert WindowManager._matches_platform('QQ', 'qq')
    assert WindowManager._matches_platform('WeChat', 'wechat')
    assert WindowManager._matches_platform('WeChat', 'wx')
    assert not WindowManager._matches_platform('Finder', 'qq')


def test_preview_crop_box(manager):
    assert manager.get_preview_crop_box(600, 1000) == (0, 0, 540, 960)
    assert manager.get_preview_crop_box(320, 480) == (0, 0, 320, 480)


def test_calculate_position():
    work = _WorkArea(0, 0, 1000, 800)
    assert WindowManager._calculate_position(work, 200, 100, 'top_left') == (0, 0)
    assert WindowManager._calculate_position(work, 200, 100, 'center') == (400, 350)
    assert WindowManager._calculate_position(work, 200, 100, 'right_center') == (800, 350)


def test_virtual_desktop_noop(manager):
    assert WindowManager.list_virtual_desktops() == [0]
    assert manager.get_system_current_virtual_desktop_index() == 0
    assert manager.move_window_to_virtual_desktop(101, 1) is False


def test_refresh_cached_window_info(manager, monkeypatch):
    manager.find_window('QQ经典农场', platform='qq')
    updated = dict(FAKE_WINDOWS[0])
    updated['left'] = 88
    monkeypatch.setattr(quartz_bridge, 'list_onscreen_windows', lambda: [updated])
    result = manager.refresh_cached_window_info()
    assert result is not None
    assert result.left == 88
