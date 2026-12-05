"""macOS Quartz / Cocoa 桥接层。

设计原则：
1. 所有 pyobjc 依赖都在函数内部延迟导入，模块本身可在任意平台被 import；
2. 上层后端只依赖本模块提供的纯 Python 数据接口，便于用 mock 做跨平台测试；
3. AppleScript 作为 Quartz 不可用时的降级通道（无需第三方依赖）。

注意：macOS 的窗口控制（激活/移动/隐藏）需要「辅助功能」权限。
"""

from __future__ import annotations

import ctypes
import functools
import subprocess
from typing import Any

_ESCAPE_KEYCODE = 53


@functools.lru_cache(maxsize=1)
def _quartz() -> Any | None:
    """延迟加载 Quartz，不可用时返回 None。"""
    try:
        import Quartz  # type: ignore

        return Quartz
    except Exception:
        return None


@functools.lru_cache(maxsize=1)
def _appkit() -> Any | None:
    """延迟加载 AppKit，不可用时返回 None。"""
    try:
        from AppKit import NSRunningApplication  # type: ignore

        return NSRunningApplication
    except Exception:
        return None


def is_quartz_available() -> bool:
    """Quartz（pyobjc）是否可用。"""
    return _quartz() is not None


def _run_applescript(script: str) -> bool:
    """执行 AppleScript，成功返回 True。"""
    try:
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        return result.returncode == 0
    except Exception:
        return False


def _as_window_info(entry: dict) -> dict[str, Any] | None:
    """把 CGWindowListCopyWindowInfo 条目归一化为纯字典。"""
    try:
        bounds = dict(entry.get('kCGWindowBounds') or {})
        left = int(float(bounds.get('X') or 0))
        top = int(float(bounds.get('Y') or 0))
        width = int(float(bounds.get('Width') or 0))
        height = int(float(bounds.get('Height') or 0))
        if width <= 0 or height <= 0:
            return None
        window_id = int(entry.get('kCGWindowNumber') or 0)
        if window_id <= 0:
            return None
        return {
            'id': window_id,
            'title': str(entry.get('kCGWindowName') or ''),
            'left': left,
            'top': top,
            'width': width,
            'height': height,
            'pid': int(entry.get('kCGWindowOwnerPID') or 0),
            'process_name': str(entry.get('kCGWindowOwnerName') or ''),
            'layer': int(entry.get('kCGWindowLayer') or 0),
        }
    except Exception:
        return None


def list_onscreen_windows() -> list[dict[str, Any]]:
    """列出屏幕上的窗口（含窗口 ID、位置、尺寸、进程名）。"""
    quartz = _quartz()
    if quartz is None:
        return []
    try:
        options = (
            int(quartz.kCGWindowListOptionOnScreenOnly)
            | int(quartz.kCGWindowListExcludeDesktopElements)
        )
        raw = quartz.CGWindowListCopyWindowInfo(options, int(quartz.kCGNullWindowID))
        if not raw:
            return []
        windows: list[dict[str, Any]] = []
        for entry in raw:
            item = _as_window_info(dict(entry))
            if item is not None:
                windows.append(item)
        return windows
    except Exception:
        return []


def list_displays() -> list[dict[str, Any]]:
    """列出在线显示器信息（Quartz 全局坐标，左上角为原点）。"""
    quartz = _quartz()
    if quartz is None:
        return []
    try:
        max_displays = 16
        count, display_ids, _err = quartz.CGGetOnlineDisplayList(max_displays, None, None)
        if not count or not display_ids:
            return []
        displays: list[dict[str, Any]] = []
        for index in range(int(count)):
            display_id = int(display_ids[index])
            rect = quartz.CGDisplayBounds(display_id)
            left = int(round(float(rect.origin.x)))
            top = int(round(float(rect.origin.y)))
            right = int(round(float(rect.origin.x + rect.size.width)))
            bottom = int(round(float(rect.origin.y + rect.size.height)))
            try:
                is_builtin = bool(quartz.CGDisplayIsBuiltin(display_id))
            except Exception:
                is_builtin = False
            displays.append(
                {
                    'index': index,
                    'id': display_id,
                    'left': left,
                    'top': top,
                    'right': right,
                    'bottom': bottom,
                    'width': right - left,
                    'height': bottom - top,
                    'is_primary': is_builtin or index == 0,
                }
            )
        return displays
    except Exception:
        return []


def get_window_bounds(window_id: int) -> tuple[int, int, int, int] | None:
    """读取窗口边界 (left, top, right, bottom)。"""
    for item in list_onscreen_windows():
        if item['id'] == int(window_id):
            return (
                item['left'],
                item['top'],
                item['left'] + item['width'],
                item['top'] + item['height'],
            )
    return None


def activate_window(pid: int, process_name: str = '') -> bool:
    """把目标进程切换到前台。"""
    appkit = _appkit()
    if appkit is not None and int(pid) > 0:
        try:
            running = appkit.runningApplicationWithProcessIdentifier_(int(pid))
            if running is not None:
                # NSApplicationActivateIgnoringOtherApps = 1
                return bool(running.activateWithOptions_(1))
        except Exception:
            pass

    name = str(process_name or '').strip()
    if not name:
        return False
    script = f'tell application "System Events" to set frontmost of process "{name}" to true'
    return _run_applescript(script)


def set_window_bounds(process_name: str, left: int, top: int, width: int, height: int) -> bool:
    """通过 AppleScript 设置窗口位置和大小（需要辅助功能权限）。"""
    name = str(process_name or '').strip()
    if not name:
        return False
    script = (
        f'tell application "System Events" to tell process "{name}"\n'
        f'  set position of window 1 to {{{int(left)}, {int(top)}}}\n'
        f'  set size of window 1 to {{{int(width)}, {int(height)}}}\n'
        'end tell'
    )
    return _run_applescript(script)


def set_process_visible(process_name: str, visible: bool) -> bool:
    """隐藏/显示整个进程（macOS 不能只隐藏单个窗口）。"""
    name = str(process_name or '').strip()
    if not name:
        return False
    flag = 'true' if visible else 'false'
    script = f'tell application "System Events" to set visible of process "{name}" to {flag}'
    return _run_applescript(script)


def close_window(window_id: int) -> bool:
    """按窗口 ID 关闭其所属进程（macOS 无 WM_CLOSE 等价消息）。"""
    if int(window_id or 0) <= 0:
        return True
    for item in list_onscreen_windows():
        if item['id'] != int(window_id):
            continue
        appkit = _appkit()
        pid = int(item.get('pid') or 0)
        if appkit is not None and pid > 0:
            try:
                running = appkit.runningApplicationWithProcessIdentifier_(pid)
                if running is not None:
                    return bool(running.terminate())
            except Exception:
                pass
        name = str(item.get('process_name') or '').strip()
        if name:
            return _run_applescript(f'tell application "System Events" to quit process "{name}"')
    return True


def post_mouse_event(
    event_type: int,
    x: int,
    y: int,
    button: int | None = None,
) -> bool:
    """投递一个 Quartz 鼠标事件。"""
    quartz = _quartz()
    if quartz is None:
        return False
    try:
        point = quartz.CGPointMake(float(x), float(y))
        if button is None:
            event = quartz.CGEventCreateMouseEvent(None, int(event_type), point, 0)
        else:
            event = quartz.CGEventCreateMouseEvent(None, int(event_type), point, int(button))
        if event is None:
            return False
        quartz.CGEventPost(int(quartz.kCGHIDEventTap), event)
        return True
    except Exception:
        return False


def post_escape() -> bool:
    """发送 ESC 按键。"""
    quartz = _quartz()
    if quartz is None:
        return False
    try:
        down = quartz.CGEventCreateKeyboardEvent(None, _ESCAPE_KEYCODE, True)
        up = quartz.CGEventCreateKeyboardEvent(None, _ESCAPE_KEYCODE, False)
        if down is None or up is None:
            return False
        tap = int(quartz.kCGHIDEventTap)
        quartz.CGEventPost(tap, down)
        quartz.CGEventPost(tap, up)
        return True
    except Exception:
        return False


def capture_window_image(window_id: int) -> Any | None:
    """按窗口 ID 截取 CGImage（可在窗口被遮挡时工作）。"""
    quartz = _quartz()
    if quartz is None:
        return None
    try:
        options = int(quartz.kCGWindowImageBoundsIgnoreFraming)
        if hasattr(quartz, 'kCGWindowImageShouldBeOpaque'):
            options |= int(quartz.kCGWindowImageShouldBeOpaque)
        image = quartz.CGWindowListCreateImage(
            quartz.CGRectNull,
            int(quartz.kCGWindowListOptionIncludingWindow),
            int(window_id),
            options,
        )
        return image
    except Exception:
        return None


def cgimage_to_pil(image: Any) -> Any | None:
    """把 CGImage 转成 PIL.Image（RGB）。"""
    quartz = _quartz()
    if quartz is None or image is None:
        return None
    try:
        from PIL import Image

        width = int(quartz.CGImageGetWidth(image))
        height = int(quartz.CGImageGetHeight(image))
        if width <= 0 or height <= 0:
            return None

        bitmap = quartz.CGBitmapContextCreate(
            None,
            width,
            height,
            8,
            width * 4,
            quartz.CGColorSpaceCreateDeviceRGB(),
            int(quartz.kCGImageAlphaPremultipliedLast) | int(quartz.kCGBitmapByteOrder32Big),
        )
        if bitmap is None:
            return None
        try:
            quartz.CGContextDrawImage(
                bitmap, quartz.CGRectMake(0, 0, width, height), image
            )
            data = quartz.CGBitmapContextGetData(bitmap)
            if not data:
                return None
            raw = ctypes.string_at(data, width * height * 4)
            pil = Image.frombytes('RGBA', (width, height), raw, 'raw', 'RGBA')
            return pil.convert('RGB')
        finally:
            quartz.CGContextRelease(bitmap)
    except Exception:
        return None
