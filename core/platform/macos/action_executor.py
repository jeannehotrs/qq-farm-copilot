"""macOS 点击/拖拽执行器。

基于 Quartz CGEvent 投递系统级鼠标事件。
macOS 没有 Windows SendMessage 那种「向隐藏窗口发消息」的能力，
因此 BACKGROUND 模式在 macOS 上会退化为「激活窗口 + 前台事件」，
上层接口与 Windows 版完全一致。
"""

from __future__ import annotations

import math
import random
import time

from loguru import logger

from core.platform.macos import quartz_bridge
from models.config import RunMode
from models.farm_state import Action, OperationResult
from utils.run_mode_decorator import UNSET
from utils.run_mode_decorator import Config as DecoratorConfig

# Quartz 鼠标事件类型（与 Windows 常量值不同）
CG_EVENT_MOUSE_MOVED = 0x02
CG_EVENT_LEFT_MOUSE_DOWN = 0x01
CG_EVENT_LEFT_MOUSE_UP = 0x04
CG_EVENT_LEFT_MOUSE_DRAGGED = 0x05
CG_MOUSE_BUTTON_LEFT = 0


class ActionExecutor:
    """负责点击/拖拽执行，macOS 使用 Quartz CGEvent。"""

    def __init__(
        self,
        window_rect: tuple[int, int, int, int],
        *,
        hwnd: int | None = None,
        run_mode: RunMode = RunMode.BACKGROUND,
        delay_min: float = 0.5,
        delay_max: float = 2.0,
        click_offset: int = 5,
    ):
        self._window_left = window_rect[0]
        self._window_top = window_rect[1]
        self._window_width = window_rect[2]
        self._window_height = window_rect[3]
        self._hwnd = hwnd
        self._run_mode = run_mode
        self._delay_min = delay_min
        self._delay_max = delay_max
        self._click_offset = click_offset

    def update_window_rect(self, rect: tuple[int, int, int, int]):
        self._window_left, self._window_top = rect[0], rect[1]
        self._window_width, self._window_height = rect[2], rect[3]

    def update_window_handle(self, hwnd: int | None):
        self._hwnd = hwnd

    def update_run_mode(self, run_mode: RunMode):
        self._run_mode = run_mode

    def get_run_mode(self) -> RunMode:
        return self._run_mode

    def resolve_dispatch_option(self, key: str):
        if key == 'RUN_MODE':
            return self._run_mode
        return UNSET

    def is_background_enabled(self) -> bool:
        """macOS 无法向隐藏窗口投递事件，因此始终返回 False。"""
        return False

    def relative_to_absolute(self, rel_x: int, rel_y: int) -> tuple[int, int]:
        return self._window_left + int(rel_x), self._window_top + int(rel_y)

    def _random_offset(self) -> tuple[int, int]:
        return (
            random.randint(-int(self._click_offset), int(self._click_offset)),
            random.randint(-int(self._click_offset), int(self._click_offset)),
        )

    def _random_delay(self):
        dmin = min(float(self._delay_min), float(self._delay_max))
        dmax = max(float(self._delay_min), float(self._delay_max))
        time.sleep(random.uniform(dmin, dmax))

    @staticmethod
    def _format_action_name(desc: str) -> str:
        text = str(desc or '').strip()
        return text.upper() if text else 'CLICK'

    def _in_window(self, abs_x: int, abs_y: int) -> bool:
        return (
            self._window_left <= abs_x <= self._window_left + self._window_width
            and self._window_top <= abs_y <= self._window_top + self._window_height
        )

    def _move_cursor(self, abs_x: int, abs_y: int, *, dragged: bool = False) -> bool:
        event_type = CG_EVENT_LEFT_MOUSE_DRAGGED if dragged else CG_EVENT_MOUSE_MOVED
        return quartz_bridge.post_mouse_event(event_type, int(abs_x), int(abs_y))

    def _mouse_left_down(self) -> bool:
        return quartz_bridge.post_mouse_event(
            CG_EVENT_LEFT_MOUSE_DOWN, 0, 0, CG_MOUSE_BUTTON_LEFT
        )

    def _mouse_left_up(self) -> bool:
        return quartz_bridge.post_mouse_event(
            CG_EVENT_LEFT_MOUSE_UP, 0, 0, CG_MOUSE_BUTTON_LEFT
        )

    def click_absolute(
        self,
        x: int,
        y: int,
        *,
        desc: str = 'click',
        rel_x: int | None = None,
        rel_y: int | None = None,
    ) -> bool:
        """在屏幕绝对坐标处执行一次点击。"""
        _ = (rel_x, rel_y)
        try:
            abs_x, abs_y = int(x), int(y)
        except Exception:
            logger.error(f'{self._format_action_name(desc)} 失败: 坐标格式非法')
            return False

        if not self._in_window(abs_x, abs_y):
            logger.warning(f'{self._format_action_name(desc)} 越界: ({abs_x}, {abs_y})')
            return False

        try:
            if not self._move_cursor(abs_x, abs_y):
                return False
            time.sleep(0.02)
            if not self._mouse_left_down():
                return False
            time.sleep(0.03)
            self._mouse_left_up()
            return True
        except Exception as exc:
            logger.error(f'{self._format_action_name(desc)} 失败: {exc}')
            return False

    def move_abs(self, x: int, y: int, duration: float = 0.0) -> bool:
        return self._move_cursor(int(x), int(y))

    def mouse_down(self) -> bool:
        return self._mouse_left_down()

    def mouse_up(self) -> bool:
        return self._mouse_left_up()

    def execute_action(self, action: Action) -> OperationResult:
        """执行单个操作。"""
        pos = action.click_position
        if not pos or 'x' not in pos or 'y' not in pos:
            return OperationResult(
                action=action, success=False, message='缺少点击坐标', timestamp=time.time()
            )

        exec_pos = action.extra.get('live_click_position', {}) if isinstance(action.extra, dict) else {}
        if exec_pos and 'x' in exec_pos and 'y' in exec_pos:
            target_rel_x, target_rel_y = int(exec_pos['x']), int(exec_pos['y'])
        else:
            target_rel_x, target_rel_y = int(pos['x']), int(pos['y'])

        abs_x, abs_y = self.relative_to_absolute(target_rel_x, target_rel_y)
        if not self._in_window(abs_x, abs_y):
            return OperationResult(
                action=action,
                success=False,
                message=f'坐标 ({abs_x},{abs_y}) 超出窗口范围',
                timestamp=time.time(),
            )

        desc = str(action.description or 'click')
        success = self.click_absolute(abs_x, abs_y, desc=desc, rel_x=int(pos['x']), rel_y=int(pos['y']))
        self._random_delay()
        return OperationResult(
            action=action,
            success=success,
            message=desc if success else '点击失败',
            timestamp=time.time(),
        )

    def execute_actions(self, actions: list[Action], max_count: int = 20) -> list[OperationResult]:
        """按优先级执行操作序列。"""
        results: list[OperationResult] = []
        executed = 0
        for action in actions:
            if executed >= max_count:
                logger.info(f'已达到单轮最大操作数 {max_count}，停止执行')
                break
            logger.info(f'执行: {action.description} (优先级:{action.priority})')
            result = self.execute_action(action)
            results.append(result)
            if result.success:
                executed += 1
                logger.info(f'✓ {action.description}')
            else:
                logger.warning(f'✗ {action.description}: {result.message}')
        return results

    def _swipe_quartz(
        self,
        p1: tuple[int, int],
        p2: tuple[int, int],
        *,
        speed: float = 15.0,
        hold: float = 0.0,
        rel_p1: tuple[int, int] | None = None,
        rel_p2: tuple[int, int] | None = None,
    ) -> bool:
        """macOS 前后台共用的 Quartz 滑动实现。"""
        try:
            x1, y1, x2, y2 = int(p1[0]), int(p1[1]), int(p2[0]), int(p2[1])
        except Exception:
            logger.error('滑动失败: 坐标格式非法')
            return False

        if not self._in_window(x1, y1) or not self._in_window(x2, y2):
            logger.warning(f'滑动越界: ({x1}, {y1}) -> ({x2}, {y2})')
            return False

        distance = math.hypot(x2 - x1, y2 - y1)
        if distance <= 0:
            return True

        speed_value = max(0.1, float(speed)) * 1.8
        duration = distance / speed_value / 1000.0 * 33.0
        duration = max(0.05, min(0.35, duration))
        hold_value = max(0.0, float(hold))

        log_p1 = (int(rel_p1[0]), int(rel_p1[1])) if rel_p1 else (x1, y1)
        log_p2 = (int(rel_p2[0]), int(rel_p2[1])) if rel_p2 else (x2, y2)

        pressed = False
        try:
            if not self._move_cursor(x1, y1):
                return False
            time.sleep(0.03)
            if not self._mouse_left_down():
                return False
            pressed = True

            steps = max(2, int(distance / 12))
            for index in range(1, steps + 1):
                ratio = index / steps
                # 轻微减速，贴近 Windows 版轨迹手感
                eased = 1 - (1 - ratio) ** 2
                cx = int(x1 + (x2 - x1) * eased)
                cy = int(y1 + (y2 - y1) * eased)
                self._move_cursor(cx, cy, dragged=True)
                time.sleep(duration / steps)

            if hold_value > 0:
                time.sleep(hold_value)
            self._mouse_left_up()
            pressed = False
            logger.info(f'滑动: ({log_p1[0]}, {log_p1[1]}) -> ({log_p2[0]}, {log_p2[1]})')
            return True
        except Exception as exc:
            logger.error(f'滑动失败: {exc}')
            return False
        finally:
            if pressed:
                try:
                    self._mouse_left_up()
                except Exception:
                    pass

    @DecoratorConfig.when(RUN_MODE=RunMode.BACKGROUND)
    def swipe_absolute(
        self,
        p1: tuple[int, int],
        p2: tuple[int, int],
        *,
        speed: float = 15.0,
        hold: float = 0.0,
        rel_p1: tuple[int, int] | None = None,
        rel_p2: tuple[int, int] | None = None,
    ) -> bool:
        """后台模式滑动（macOS 退化为 Quartz 前台事件）。"""
        return self._swipe_quartz(p1, p2, speed=speed, hold=hold, rel_p1=rel_p1, rel_p2=rel_p2)

    @DecoratorConfig.when(RUN_MODE=RunMode.FOREGROUND)
    def swipe_absolute(
        self,
        p1: tuple[int, int],
        p2: tuple[int, int],
        *,
        speed: float = 15.0,
        hold: float = 0.0,
        rel_p1: tuple[int, int] | None = None,
        rel_p2: tuple[int, int] | None = None,
    ) -> bool:
        """前台模式滑动。"""
        return self._swipe_quartz(p1, p2, speed=speed, hold=hold, rel_p1=rel_p1, rel_p2=rel_p2)
