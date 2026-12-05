"""验证平台分发器在 darwin 下选择 macOS 后端。"""

from __future__ import annotations

import importlib
import sys


def test_platform_dispatch_selects_macos_backend(monkeypatch):
    monkeypatch.setattr(sys, 'platform', 'darwin')

    import core.platform.window_manager as wm
    import core.platform.screen_capture as sc
    import core.platform.action_executor as ae
    import core.platform.wechat_mouse_guard as wg
    import utils.win_registry as registry
    import utils.win_input as win_input

    for module in (wm, sc, ae, wg, registry, win_input):
        importlib.reload(module)

    assert wm.WindowManager.__module__ == 'core.platform.macos.window_manager'
    assert sc.ScreenCapture.__module__ == 'core.platform.macos.screen_capture'
    assert ae.ActionExecutor.__module__ == 'core.platform.macos.action_executor'
    assert wg.WeChatMouseGuard.__module__ == 'core.platform.macos.wechat_mouse_guard'
    assert registry.read_current_user_string.__module__ == 'utils.macos_prefs'
