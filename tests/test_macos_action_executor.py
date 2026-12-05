"""macOS 点击执行器测试（mock Quartz 事件）。"""

from __future__ import annotations

import pytest

from core.platform.macos import action_executor as ae_module
from core.platform.macos.action_executor import ActionExecutor
from models.config import RunMode
from models.farm_state import Action


@pytest.fixture
def executor(monkeypatch):
    calls: list[tuple] = []
    monkeypatch.setattr(
        ae_module.quartz_bridge,
        'post_mouse_event',
        lambda event_type, x, y, button=None: calls.append((event_type, x, y, button)) or True,
    )
    instance = ActionExecutor(
        (0, 0, 200, 200),
        hwnd=101,
        run_mode=RunMode.BACKGROUND,
        delay_min=0,
        delay_max=0,
    )
    return instance, calls


def test_click_absolute_inside_window(executor):
    instance, calls = executor
    assert instance.click_absolute(10, 20) is True
    assert len(calls) == 3
    assert calls[0][1:3] == (10, 20)


def test_click_absolute_outside_window(executor):
    instance, calls = executor
    assert instance.click_absolute(500, 500) is False
    assert calls == []


def test_execute_action_uses_live_click_position(executor):
    instance, calls = executor
    action = Action(
        type='harvest',
        click_position={'x': 30, 'y': 40},
        description='收获',
        extra={'live_click_position': {'x': 50, 'y': 60}},
    )
    result = instance.execute_action(action)
    assert result.success is True
    assert calls[0][1:3] == (50, 60)


def test_execute_action_rejects_out_of_range(executor):
    instance, _calls = executor
    action = Action(type='harvest', click_position={'x': 900, 'y': 900})
    result = instance.execute_action(action)
    assert result.success is False
    assert '超出窗口范围' in result.message


def test_background_mode_disabled_on_macos(executor):
    instance, _calls = executor
    assert instance.is_background_enabled() is False
