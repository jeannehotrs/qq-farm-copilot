"""macOS 截图后端测试（mock CGImage）。"""

from __future__ import annotations

import PIL.Image
import pytest

from core.exceptions import WindowCaptureError
from core.platform.macos import screen_capture as sc_module
from core.platform.macos.screen_capture import ScreenCapture
from models.config import RunMode


def test_capture_window_print(monkeypatch, tmp_path):
    image = PIL.Image.new('RGB', (540, 960), color=(20, 30, 40))
    monkeypatch.setattr(sc_module.quartz_bridge, 'capture_window_image', lambda _id: object())
    monkeypatch.setattr(sc_module.quartz_bridge, 'cgimage_to_pil', lambda _image: image)

    capture = ScreenCapture(str(tmp_path), RunMode.BACKGROUND)
    result = capture.capture_window_print(101)
    assert result is not None
    assert result.size == (540, 960)


def test_foreground_capture_uses_region(monkeypatch, tmp_path):
    image = PIL.Image.new('RGB', (100, 100))
    capture = ScreenCapture(str(tmp_path), RunMode.FOREGROUND)
    monkeypatch.setattr(capture, 'capture_region', lambda rect: image)
    assert capture.capture((0, 0, 100, 100), hwnd=101) is image


def test_repeated_capture_failure_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(sc_module.quartz_bridge, 'capture_window_image', lambda _id: None)
    capture = ScreenCapture(str(tmp_path), RunMode.BACKGROUND)
    with pytest.raises(WindowCaptureError):
        for _ in range(25):
            capture.capture_window_print(999)
