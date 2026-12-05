"""模拟 macOS 平台，验证所有非 GUI 模块可导入（无 Windows-only 依赖残留）。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_all_modules_import_under_darwin():
    modules = []
    for path in sorted(ROOT.rglob('*.py')):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in {'tests', 'tools', 'build'} or rel.name == 'main.py':
            continue
        if rel.parts[:2] == ('core', 'platform') and 'windows' in rel.parts:
            continue
        if rel.name.startswith('_win_registry'):
            continue
        modules.append('.'.join(rel.with_suffix('').parts))

    # 预先加载 urllib/http，避免 Windows Python 在模拟 darwin 时寻找 _scproxy。
    code = f'''
import sys, importlib
import urllib.request, urllib.parse, http.client, ssl
sys.platform = "darwin"
failed = []
for mod in {modules!r}:
    try:
        importlib.import_module(mod)
    except ModuleNotFoundError as exc:
        if any(name in str(exc) for name in ("PyQt6", "qfluentwidgets")):
            continue
        failed.append((mod, str(exc)))
    except Exception as exc:
        failed.append((mod, repr(exc)))
print("FAILED=" + repr(failed))
'''
    result = subprocess.run(
        [sys.executable, '-c', code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert 'FAILED=[]' in result.stdout, result.stdout[-4000:]
