"""macOS 屏幕捕获模块。

- 前台区域截图：mss（macOS 上通过 Quartz 实现）
- 后台窗口截图：CGWindowListCreateImage（按窗口 ID 抓取，可捕获被遮挡窗口）
"""

from __future__ import annotations

import os
import threading
import time

import mss
from loguru import logger
from PIL import Image

from core.exceptions import WindowCaptureError
from core.platform.macos import quartz_bridge
from models.config import RunMode
from utils.image_utils import save_screenshot
from utils.run_mode_decorator import UNSET
from utils.run_mode_decorator import Config as DecoratorConfig


class ScreenCapture:
    """提供前台区域截图与后台窗口截图能力（macOS 后端）。"""

    PRINT_WINDOW_FAILURE_RAISE_SECONDS = 6.0
    PRINT_WINDOW_FAILURE_RAISE_COUNT = 20

    def __init__(
        self,
        save_dir: str = 'screenshots',
        run_mode: RunMode = RunMode.BACKGROUND,
    ):
        self._save_dir = save_dir
        self._run_mode = run_mode
        self._mss_local = threading.local()
        self._print_failure_started_at = 0.0
        self._print_failure_count = 0
        self._print_failure_reason = ''
        os.makedirs(save_dir, exist_ok=True)

    def update_run_mode(self, run_mode: RunMode):
        self._run_mode = run_mode
        if run_mode != RunMode.BACKGROUND:
            self._reset_print_failure_state()

    def resolve_dispatch_option(self, key: str):
        if key == 'RUN_MODE':
            return self._run_mode
        return UNSET

    def _get_mss_instance(self) -> mss.mss:
        sct = getattr(self._mss_local, 'instance', None)
        if sct is None:
            sct = mss.mss()
            self._mss_local.instance = sct
        return sct

    def close(self) -> None:
        sct = getattr(self._mss_local, 'instance', None)
        if sct is None:
            return
        try:
            sct.close()
        except Exception:
            pass
        finally:
            self._mss_local.instance = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    @staticmethod
    def _make_screenshot_path(save_dir: str, prefix: str = 'farm') -> str:
        ts = time.strftime('%Y%m%d_%H%M%S')
        ms = int((time.time() % 1) * 1000)
        pid = os.getpid()
        filename = f'{prefix}_{ts}_{ms:03d}_{pid}.png'
        return os.path.join(save_dir, filename)

    def capture_region(self, rect: tuple[int, int, int, int]) -> Image.Image | None:
        """前台区域截图：rect=(left, top, width, height)。"""
        left, top, width, height = rect
        monitor = {
            'left': left,
            'top': top,
            'width': width,
            'height': height,
        }
        try:
            screenshot = self._get_mss_instance().grab(monitor)
            image = Image.frombytes('RGB', screenshot.size, screenshot.bgra, 'raw', 'BGRX')
            return image
        except Exception as exc:
            logger.error(f'截屏失败: {exc}')
            return None

    def _capture_window_image(
        self,
        window_id: int,
        *,
        include_frame: bool,
        log_prefix: str,
    ) -> Image.Image | None:
        """按窗口 ID 截取窗口内容。"""
        try:
            cg_image = quartz_bridge.capture_window_image(int(window_id))
            if cg_image is None:
                if not include_frame:
                    self._record_print_failure(f'window_id={window_id} unavailable')
                logger.warning(f'{log_prefix}: 窗口不可访问 window_id={window_id}')
                return None

            image = self._cgimage_to_pil_framed(cg_image)
            if image is None:
                self._record_print_failure(f'window_id={window_id} convert_failed')
                logger.warning(f'{log_prefix}: 位图转换失败 window_id={window_id}')
                return None

            self._reset_print_failure_state()
            return image
        except WindowCaptureError:
            raise
        except Exception as exc:
            self._record_print_failure(str(exc))
            logger.warning(f'{log_prefix}: {exc}')
            return None

    @staticmethod
    def _cgimage_to_pil_framed(cg_image) -> Image.Image | None:
        """含标题栏的窗口位图转换。

        quartz_bridge.cgimage_to_pil 已使用 IgnoreFraming 选项截取，
        这里复用同一转换路径；边框差异由上层裁切逻辑处理。
        """
        return quartz_bridge.cgimage_to_pil(cg_image)

    def capture_window_print(self, hwnd: int) -> Image.Image | None:
        """后台截图：仅窗口内容区（不含标题栏）。"""
        return self._capture_window_image(
            int(hwnd or 0), include_frame=False, log_prefix='CGWindow截屏失败'
        )

    def capture_window_print_full(self, hwnd: int) -> Image.Image | None:
        """后台截图：整窗（含标题栏）。"""
        return self._capture_window_image(
            int(hwnd or 0), include_frame=True, log_prefix='CGWindow整窗截屏失败'
        )

    def _reset_print_failure_state(self) -> None:
        self._print_failure_started_at = 0.0
        self._print_failure_count = 0
        self._print_failure_reason = ''

    def _record_print_failure(self, reason: str) -> None:
        """记录连续失败；超过阈值抛异常触发上层恢复。"""
        now = time.monotonic()
        text = str(reason or 'unknown').strip() or 'unknown'
        if self._print_failure_started_at <= 0 or text != self._print_failure_reason:
            self._print_failure_started_at = now
            self._print_failure_count = 1
            self._print_failure_reason = text
            return

        self._print_failure_count += 1
        elapsed = max(0.0, now - self._print_failure_started_at)
        if elapsed >= float(self.PRINT_WINDOW_FAILURE_RAISE_SECONDS) or self._print_failure_count >= int(
            self.PRINT_WINDOW_FAILURE_RAISE_COUNT
        ):
            fail_count = int(self._print_failure_count)
            self._reset_print_failure_state()
            raise WindowCaptureError(
                f'capture failed continuously: reason={text}, elapsed={elapsed:.1f}s, count={fail_count}'
            )

    def capture(self, rect: tuple[int, int, int, int], hwnd: int | None = None) -> Image.Image | None:
        """按运行模式截图。"""
        return self._capture_by_mode(rect, int(hwnd or 0))

    @DecoratorConfig.when(RUN_MODE=RunMode.BACKGROUND)
    def _capture_by_mode(self, rect: tuple[int, int, int, int], hwnd: int) -> Image.Image | None:
        _ = rect
        if hwnd <= 0:
            return None
        return self.capture_window_print(hwnd)

    @DecoratorConfig.when(RUN_MODE=RunMode.FOREGROUND)
    def _capture_by_mode(self, rect: tuple[int, int, int, int], hwnd: int) -> Image.Image | None:
        _ = hwnd
        return self.capture_region(rect)

    def capture_and_save(
        self,
        rect: tuple[int, int, int, int],
        prefix: str = 'farm',
        *,
        hwnd: int | None = None,
    ) -> tuple[Image.Image | None, str]:
        image = self.capture(rect, hwnd=hwnd)
        if image is None:
            return None, ''
        filepath = self._make_screenshot_path(self._save_dir, prefix)
        save_screenshot(image, filepath)
        return image, filepath

    def capture_window_print_and_save(
        self,
        hwnd: int,
        prefix: str = 'farm',
    ) -> tuple[Image.Image | None, str]:
        image = self.capture_window_print(hwnd)
        if image is None:
            return None, ''
        filepath = self._make_screenshot_path(self._save_dir, prefix)
        save_screenshot(image, filepath)
        return image, filepath

    def cleanup_old_screenshots(self, max_count: int = 50):
        try:
            files = sorted(
                [
                    os.path.join(self._save_dir, f)
                    for f in os.listdir(self._save_dir)
                    if f.endswith('.png')
                ],
                key=os.path.getmtime,
            )
            if len(files) > max_count:
                for f in files[: len(files) - max_count]:
                    os.remove(f)
        except Exception as exc:
            logger.warning(f'清理截图失败: {exc}')
