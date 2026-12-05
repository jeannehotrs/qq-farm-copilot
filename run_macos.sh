#!/usr/bin/env bash
# macOS 源码启动脚本：创建虚拟环境、安装依赖并运行程序。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"

if [ ! -x "$VENV/bin/python" ]; then
  echo "[1/3] 创建 Python 虚拟环境..."
  python3 -m venv "$VENV"
else
  echo "[1/3] 复用已有虚拟环境: $VENV"
fi

echo "[2/3] 安装依赖..."
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install -r "$ROOT/requirements.txt"

echo "[3/3] 启动 QQFarmCopilot..."
cd "$ROOT"
exec "$VENV/bin/python" main.py "$@"
