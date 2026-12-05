"""macOS 窗口管理器。

使用 Quartz CGWindowList 枚举窗口与显示器，使用 AppleScript 完成
窗口激活/移动/隐藏（需要系统「辅助功能」权限）。
接口与 Windows 后端保持一致，上层无需感知平台差异。
"""

from __future__ import annotations

from dataclasses import dataclass

from loguru import logger

from core.platform.macos import quartz_bridge
from utils.app_paths import ensure_user_configs, load_config_json_object, resolve_config_file


@dataclass
class WindowInfo:
    """窗口信息（hwnd 在 macOS 上为 CGWindowID）。"""

    hwnd: int
    title: str
    left: int
    top: int
    width: int
    height: int
    pid: int = 0
    process_name: str = ''


@dataclass
class DisplayInfo:
    """显示器信息。"""

    index: int
    monitor: int
    left: int
    top: int
    right: int
    bottom: int
    work_left: int
    work_top: int
    work_right: int
    work_bottom: int
    width: int
    height: int
    work_width: int
    work_height: int
    scale_percent: int
    dpi: int
    is_primary: bool
    device_name: str = ''


@dataclass
class _WorkArea:
    """内部使用的工作区矩形。"""

    left: int
    top: int
    right: int
    bottom: int


class WindowManager:
    """macOS 窗口发现与管理器。"""

    TARGET_CLIENT_WIDTH = 540
    TARGET_CLIENT_HEIGHT = 960

    def __init__(self):
        self._cached_window: WindowInfo | None = None
        ensure_user_configs()
        self._nonclient_json_path = resolve_config_file('nonclient_metrics.json', prefer_user=True)
        self._nonclient_config = self._load_nonclient_config()
        self._last_capture_rect_is_client: bool = True
        self._virtual_desktop_warning_logged = False

    def _load_nonclient_config(self) -> dict:
        try:
            return load_config_json_object('nonclient_metrics.json', prefer_user=True)
        except Exception:
            return {}

    def _get_nonclient_metrics(self, platform: str, scale_percent: int = 100) -> tuple[int, int, int]:
        """从配置读取边框/标题栏参数，缩放值取最近匹配。"""
        cfg = self._nonclient_config or {}
        platforms = cfg.get('platforms', {}) if isinstance(cfg, dict) else {}
        platform_key = (platform or '').strip().lower()
        if platform_key not in platforms:
            platform_key = str(cfg.get('default_platform', 'qq')).lower()
        platform_cfg = platforms.get(platform_key, {})
        scales = platform_cfg.get('scales', {}) if isinstance(platform_cfg, dict) else {}

        valid_pairs: list[tuple[int, dict]] = []
        for key, value in scales.items():
            try:
                valid_pairs.append((int(key), value))
            except Exception:
                continue
        if not valid_pairs:
            return 1, 39, 100

        matched_scale, matched_value = min(
            valid_pairs, key=lambda item: abs(item[0] - int(scale_percent))
        )
        return (
            int(matched_value.get('border_width', 1)),
            int(matched_value.get('title_height', 39)),
            matched_scale,
        )

    @staticmethod
    def _matches_keyword(title: str, title_keyword: str) -> bool:
        title_text = str(title or '')
        keyword = str(title_keyword or '').strip().lower()
        if not keyword:
            return '农场' in title_text
        title_lower = title_text.lower()
        if keyword in title_lower:
            return True
        parts = [part for part in keyword.split() if part]
        return bool(parts) and all(part in title_lower for part in parts)

    @staticmethod
    def _matches_platform(process_name: str, platform: str | None) -> bool:
        """兼容 macOS 进程名与 Windows exe 名两种写法。"""
        p = str(process_name or '').strip().lower().replace('.app', '')
        target = str(platform or '').strip().lower()
        if not target:
            return False
        if target in {'qq', 'qqapp'}:
            return p == 'qq' or p.startswith('qq') or 'qq' in p
        if target in {'wechat', 'wx', 'weixin'}:
            return p.startswith('wechat') or 'weixin' in p or '微信' in p
        return False

    @staticmethod
    def _resolve_select_index(select_rule: str, total: int) -> int:
        if total <= 0:
            return 0
        text = str(select_rule or 'auto').strip().lower()
        if not text or text == 'auto':
            return 0
        if text.startswith('index:'):
            try:
                idx = int(text.split(':', 1)[1])
            except Exception:
                return 0
            if idx < 0 or idx >= total:
                logger.warning(f'窗口选择规则超出范围({text})，已回退自动选择')
                return 0
            return idx
        return 0

    @classmethod
    def list_windows(cls, title_keyword: str = 'QQ经典农场') -> list[WindowInfo]:
        """按标题关键词列出候选窗口。"""
        try:
            raw_windows = quartz_bridge.list_onscreen_windows()
            matched: list[WindowInfo] = []
            seen_ids: set[int] = set()

            def append_if_match(item: dict, *, fallback_farm: bool = False) -> None:
                title = str(item.get('title') or '')
                if not title.strip():
                    return
                if fallback_farm:
                    if '农场' not in title:
                        return
                elif not cls._matches_keyword(title, title_keyword):
                    return

                window_id = int(item.get('id') or 0)
                if window_id <= 0 or window_id in seen_ids:
                    return
                matched.append(
                    WindowInfo(
                        hwnd=window_id,
                        title=title,
                        left=int(item.get('left') or 0),
                        top=int(item.get('top') or 0),
                        width=int(item.get('width') or 0),
                        height=int(item.get('height') or 0),
                        pid=int(item.get('pid') or 0),
                        process_name=str(item.get('process_name') or ''),
                    )
                )
                seen_ids.add(window_id)

            for item in raw_windows:
                append_if_match(item)
            if not matched:
                for item in raw_windows:
                    append_if_match(item, fallback_farm=True)

            matched.sort(key=lambda info: (info.left, info.top, info.hwnd))
            return matched
        except Exception as exc:
            logger.error(f'列出窗口失败: {exc}')
            return []

    def _resolve_auto_index(self, windows: list[WindowInfo], platform: str | None) -> int | None:
        if not windows:
            return None
        target = str(platform or '').strip().lower()
        if not target:
            logger.warning('自动选窗失败: 平台为空，无法按平台匹配窗口')
            return None
        for index, info in enumerate(windows):
            if self._matches_platform(info.process_name, target):
                return index
        logger.warning(f'自动选窗失败: 未找到匹配平台窗口 平台={target}')
        return None

    def find_window(
        self,
        title_keyword: str = 'QQ经典农场',
        select_rule: str = 'auto',
        platform: str | None = None,
    ) -> WindowInfo | None:
        windows = self.list_windows(title_keyword)
        if not windows:
            logger.warning(f"未找到包含 '{title_keyword}' 的窗口")
            return None
        if str(select_rule or '').strip().lower() in {'', 'auto'}:
            target_index = self._resolve_auto_index(windows, platform)
            if target_index is None:
                return None
        else:
            target_index = self._resolve_select_index(select_rule, len(windows))
        info = windows[target_index]
        self._cached_window = info
        logger.debug(
            f'找到窗口[{target_index + 1}/{len(windows)}]: {info.title} '
            f'({info.width}x{info.height}), 平台={platform}, process={info.process_name or "unknown"}'
        )
        return info

    def get_window_rect(self) -> tuple[int, int, int, int] | None:
        if not self._cached_window:
            return None
        w = self._cached_window
        return w.left, w.top, w.width, w.height

    def get_window_handle(self) -> int | None:
        if not self._cached_window:
            return None
        return int(self._cached_window.hwnd)

    def get_cached_window(self) -> WindowInfo | None:
        return self._cached_window

    def set_cached_window(self, window: WindowInfo) -> None:
        self._cached_window = window

    def clear_cached_window(self) -> None:
        self._cached_window = None

    def activate_window(self) -> bool:
        if not self._cached_window:
            return False
        ok = quartz_bridge.activate_window(
            self._cached_window.pid, self._cached_window.process_name
        )
        if not ok:
            logger.warning('激活窗口失败：请检查「系统设置 → 隐私与安全性 → 辅助功能」授权')
        return ok

    def hide_window(self) -> bool:
        if not self._cached_window:
            return False
        ok = quartz_bridge.set_process_visible(self._cached_window.process_name, False)
        if ok:
            logger.debug('窗口已隐藏（macOS 隐藏的是整个应用进程）')
        return ok

    def show_window(self) -> bool:
        if not self._cached_window:
            return False
        ok = quartz_bridge.set_process_visible(self._cached_window.process_name, True)
        if ok:
            self.activate_window()
        return ok

    def get_capture_rect(self) -> tuple[int, int, int, int] | None:
        if not self._cached_window:
            return None
        w = self._cached_window
        self._last_capture_rect_is_client = True
        return w.left, w.top, w.width, w.height

    def is_capture_rect_client(self) -> bool:
        return self._last_capture_rect_is_client

    def list_displays(self) -> list[DisplayInfo]:
        displays: list[DisplayInfo] = []
        for item in quartz_bridge.list_displays():
            left, top = int(item['left']), int(item['top'])
            right, bottom = int(item['right']), int(item['bottom'])
            displays.append(
                DisplayInfo(
                    index=int(item['index']),
                    monitor=int(item['id']),
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    work_left=left,
                    work_top=top,
                    work_right=right,
                    work_bottom=bottom,
                    width=right - left,
                    height=bottom - top,
                    work_width=right - left,
                    work_height=bottom - top,
                    scale_percent=100,
                    dpi=72,
                    is_primary=bool(item['is_primary']),
                    device_name=f'Display {item["index"]}',
                )
            )
        return displays

    def get_display_metrics(self, hwnd: int | None = None) -> dict[str, int] | None:
        _ = hwnd
        displays = self.list_displays()
        if not displays:
            return None
        target = next((d for d in displays if d.is_primary), displays[0])
        return {
            'screen_width': target.width,
            'screen_height': target.height,
            'monitor_width': target.width,
            'monitor_height': target.height,
            'work_width': target.work_width,
            'work_height': target.work_height,
            'dpi': target.dpi,
            'scale_percent': target.scale_percent,
            'monitor_index': target.index,
        }

    @staticmethod
    def _primary_display(displays: list[DisplayInfo]) -> DisplayInfo | None:
        return next((d for d in displays if d.is_primary), displays[0] if displays else None)

    def _resolve_display_for_index(
        self, screen_index: int, hwnd: int = 0
    ) -> DisplayInfo | None:
        _ = hwnd
        displays = self.list_displays()
        if not displays:
            return None
        if int(screen_index) <= 0:
            return self._primary_display(displays)
        for display in displays:
            if display.index == int(screen_index) - 1:
                return display
        return self._primary_display(displays)

    def _get_work_area_for_screen_index(
        self, screen_index: int, hwnd: int = 0
    ) -> tuple[_WorkArea | None, DisplayInfo | None]:
        display = self._resolve_display_for_index(screen_index, hwnd)
        if display is None:
            return None, None
        return (
            _WorkArea(display.work_left, display.work_top, display.work_right, display.work_bottom),
            display,
        )

    @staticmethod
    def _calculate_position(
        work_area: _WorkArea,
        window_width: int,
        window_height: int,
        position: str = 'left_center',
    ) -> tuple[int, int]:
        wa_left, wa_top = work_area.left, work_area.top
        wa_width = work_area.right - wa_left
        wa_height = work_area.bottom - wa_top

        if position == 'center':
            x = wa_left + (wa_width - window_width) // 2
            y = wa_top + (wa_height - window_height) // 2
        elif position == 'right_center':
            x = work_area.right - window_width
            y = wa_top + (wa_height - window_height) // 2
        elif position == 'top_left':
            x, y = wa_left, wa_top
        elif position == 'top_right':
            x, y = work_area.right - window_width, wa_top
        elif position == 'left_bottom':
            x, y = wa_left, work_area.bottom - window_height
        elif position == 'right_bottom':
            x, y = work_area.right - window_width, work_area.bottom - window_height
        else:
            x = wa_left
            y = wa_top + (wa_height - window_height) // 2

        x = max(wa_left, min(int(x), work_area.right - window_width))
        y = max(wa_top, min(int(y), work_area.bottom - window_height))
        return x, y

    def resize_window(
        self,
        position: str = 'left_center',
        platform: str = 'qq',
        screen_index: int = 1,
    ) -> bool:
        """把窗口调整到目标客户区尺寸并放置到指定屏幕。"""
        if not self._cached_window:
            return False
        try:
            work_area, display = self._get_work_area_for_screen_index(
                screen_index, self._cached_window.hwnd
            )
            if work_area is None or display is None:
                logger.error('调整窗口大小失败: 无法获取目标屏幕工作区')
                return False

            border, title_height, _ = self._get_nonclient_metrics(platform, display.scale_percent)
            is_wechat = str(platform or '').strip().lower() in {'wechat', 'wx', 'weixin'}
            if is_wechat:
                target_w = self.TARGET_CLIENT_WIDTH + border * 2
                target_h = self.TARGET_CLIENT_HEIGHT + title_height + border
            else:
                target_w = self.TARGET_CLIENT_WIDTH + border * 2
                target_h = self.TARGET_CLIENT_HEIGHT + title_height + border * 2

            x, y = self._calculate_position(work_area, target_w, target_h, position)
            ok = quartz_bridge.set_window_bounds(
                self._cached_window.process_name, x, y, target_w, target_h
            )
            if ok:
                logger.debug(
                    f'窗口已调整: {target_w}x{target_h} @ ({x},{y}) '
                    f'目标客户区={self.TARGET_CLIENT_WIDTH}x{self.TARGET_CLIENT_HEIGHT}'
                )
                self._cached_window.left = x
                self._cached_window.top = y
                self._cached_window.width = target_w
                self._cached_window.height = target_h
            else:
                logger.warning('调整窗口大小失败：请检查辅助功能权限')
            return ok
        except Exception as exc:
            logger.error(f'调整窗口大小失败: {exc}')
            return False

    def get_preview_crop_margins(self, platform: str = 'qq') -> tuple[int, int, int, int]:
        if not self._cached_window:
            return 0, 0, 0, 0
        try:
            border, title_height, _ = self._get_nonclient_metrics(platform)
            return (
                max(0, border),
                max(0, title_height + border),
                max(0, border),
                max(0, border),
            )
        except Exception:
            return 0, 0, 0, 0

    def crop_window_image_for_preview(self, image, platform: str = 'qq'):
        if image is None:
            return image
        width, height = image.size
        x1, y1, crop_w, crop_h = self.get_preview_crop_box(width, height, platform)
        if crop_w == width and crop_h == height and x1 == 0 and y1 == 0:
            return image
        return image.crop((x1, y1, x1 + crop_w, y1 + crop_h))

    def get_preview_crop_box(
        self, raw_width: int, raw_height: int, platform: str = 'qq'
    ) -> tuple[int, int, int, int]:
        width, height = int(raw_width), int(raw_height)
        target_w, target_h = self.TARGET_CLIENT_WIDTH, self.TARGET_CLIENT_HEIGHT
        if width >= target_w and height >= target_h:
            left_pref, top_pref, _, _ = self.get_preview_crop_margins(platform)
            x1 = min(max(0, int(left_pref)), max(0, width - target_w))
            y1 = min(max(0, int(top_pref)), max(0, height - target_h))
            return x1, y1, target_w, target_h
        return 0, 0, width, height

    @staticmethod
    def _get_window_pid(hwnd: int) -> int:
        for item in quartz_bridge.list_onscreen_windows():
            if item['id'] == int(hwnd):
                return int(item['pid'] or 0)
        return 0

    @staticmethod
    def _get_process_name(pid: int) -> str:
        for item in quartz_bridge.list_onscreen_windows():
            if item['pid'] == int(pid):
                return str(item['process_name'] or '')
        return ''

    @staticmethod
    def _try_close_wechat_sidebar(hwnd: int, outer_w: int, outer_h: int) -> bool:
        _ = (hwnd, outer_w, outer_h)
        return False

    @classmethod
    def _get_root_window_handle(cls, hwnd: int) -> int:
        return int(hwnd or 0)

    @staticmethod
    def list_virtual_desktops() -> list[int]:
        """macOS Spaces 不支持通过公开 API 精确控制，统一返回主空间。"""
        return [0]

    def get_system_current_virtual_desktop_index(self) -> int:
        return 0

    def get_current_virtual_desktop_index(self, hwnd: int) -> int:
        _ = hwnd
        return 0

    def move_window_to_virtual_desktop(
        self, hwnd: int, target_desktop_index: int
    ) -> bool:
        _ = (hwnd, target_desktop_index)
        if not self._virtual_desktop_warning_logged:
            logger.warning('macOS 不支持程序化切换 Spaces，已忽略虚拟桌面配置')
            self._virtual_desktop_warning_logged = True
        return False

    @staticmethod
    def _is_hwnd_transparent_hidden(hwnd: int) -> bool:
        _ = hwnd
        return False

    def is_window_hidden(self) -> bool:
        return False

    def is_window_visible(self) -> bool:
        if not self._cached_window:
            return False
        return any(
            item['id'] == int(self._cached_window.hwnd)
            for item in quartz_bridge.list_onscreen_windows()
        )

    def refresh_window_info(
        self,
        title_keyword: str = 'QQ农场',
        select_rule: str = 'auto',
        platform: str | None = None,
    ) -> WindowInfo | None:
        return self.find_window(title_keyword, select_rule, platform)

    def refresh_cached_window_info(self) -> WindowInfo | None:
        if not self._cached_window:
            return None
        target_id = int(self._cached_window.hwnd)
        for item in quartz_bridge.list_onscreen_windows():
            if item['id'] == target_id:
                self._cached_window.left = int(item['left'])
                self._cached_window.top = int(item['top'])
                self._cached_window.width = int(item['width'])
                self._cached_window.height = int(item['height'])
                self._cached_window.title = str(item['title'] or self._cached_window.title)
                return self._cached_window
        return None
