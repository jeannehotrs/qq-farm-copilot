"""Quartz 桥接层数据归一化与降级测试。"""

from __future__ import annotations

from types import SimpleNamespace

from core.platform.macos import quartz_bridge


def test_as_window_info_normalizes_fields():
    item = quartz_bridge._as_window_info(
        {
            'kCGWindowNumber': 42,
            'kCGWindowName': 'QQ经典农场',
            'kCGWindowOwnerPID': 1234,
            'kCGWindowOwnerName': 'QQ',
            'kCGWindowLayer': 0,
            'kCGWindowBounds': {'X': '10', 'Y': '20', 'Width': '540', 'Height': '960'},
        }
    )
    assert item == {
        'id': 42,
        'title': 'QQ经典农场',
        'left': 10,
        'top': 20,
        'width': 540,
        'height': 960,
        'pid': 1234,
        'process_name': 'QQ',
        'layer': 0,
    }


def test_as_window_info_ignores_zero_size():
    assert quartz_bridge._as_window_info(
        {'kCGWindowNumber': 1, 'kCGWindowBounds': {'Width': 0, 'Height': 10}}
    ) is None


def test_applescript_runner(monkeypatch):
    monkeypatch.setattr(
        quartz_bridge.subprocess,
        'run',
        lambda *a, **k: SimpleNamespace(returncode=0, stderr=''),
    )
    assert quartz_bridge._run_applescript('tell application "System Events" to beep') is True


def test_no_quartz_degrades_gracefully(monkeypatch):
    monkeypatch.setattr(quartz_bridge, '_quartz', lambda: None)
    monkeypatch.setattr(quartz_bridge, '_appkit', lambda: None)
    assert quartz_bridge.list_onscreen_windows() == []
    assert quartz_bridge.list_displays() == []
    assert quartz_bridge.post_escape() is False
    assert quartz_bridge.post_mouse_event(1, 0, 0) is False
