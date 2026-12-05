"""macOS 通知渠道测试。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from utils import notify


def test_osascript_quote_escapes_special_chars():
    assert notify._osascript_quote('a"b\\c') == '"a\\"b\\\\c"'


@pytest.mark.parametrize('returncode,expected', [(0, True), (1, False)])
def test_send_macos_notification(monkeypatch, returncode, expected):
    captured = {}

    def fake_run(args, **kwargs):
        captured['args'] = args
        return SimpleNamespace(returncode=returncode, stderr='err')

    monkeypatch.setattr(notify.subprocess, 'run', fake_run)
    assert notify._send_macos_notification(title='标题', content='内容') is expected
    assert captured['args'][0] == 'osascript'
    assert 'display notification' in captured['args'][2]
