#!/usr/bin/env bash
# QQFarmCopilot — macOS 源码启动脚本
#
# 设计要点（针对 Parallels / 网络共享卷）：
#   1. 虚拟环境固定建在 ~/Library/Application Support/QQFarmCopilot/venv，
#      不写入项目目录 —— 共享卷（/Volumes/...）不支持符号链接，
#      python -m venv 会直接 SIGABRT 崩溃。
#   2. venv 使用 --copies 模式，不创建 python 软链。
#   3. 项目位于共享卷时，自动同步一份到本地副本再运行，
#      避免 Python 在网络卷上的 I/O 与权限问题。
#   4. 自动挑选 Python >= 3.10 的解释器。
#
# 用法：
#   ./run_macos.sh                 # 首次自动建环境、装依赖、启动
#   ./run_macos.sh --reinstall     # 删除并重建虚拟环境
#   ./run_macos.sh --copy          # 强制同步到本地副本后运行
#   ./run_macos.sh --inplace       # 强制在项目原目录运行（不复制到本地）
#   ./run_macos.sh --no-install    # 跳过依赖安装，直接启动
#   ./run_macos.sh --install-python # 用 Homebrew 安装 python@3.12 后再启动
#   ./run_macos.sh --bootstrap-python # 免管理员权限，自动下载便携版 Python
#   ./run_macos.sh --help          # 显示帮助
#   其余参数会透传给 main.py
# ----------
# 注意：不使用 set -u —— macOS 自带 bash 3.2 在「赋值 + 命令替换」等场景下
# 会因 unbound variable 直接中止脚本，且报错行号容易误导。
set -eo pipefail

APP_NAME="QQFarmCopilot"
SUPPORT_DIR="$HOME/Library/Application Support/$APP_NAME"
VENV_DIR="$SUPPORT_DIR/venv"
LOCAL_APP_DIR="$SUPPORT_DIR/app"
VENV_LOG="$SUPPORT_DIR/venv-error.log"
VERSION_MARKER="$SUPPORT_DIR/venv-version"
LAUNCH_LOG="$SUPPORT_DIR/launcher.log"

info() { printf '\033[36m%s\033[0m\n' "$*"; }
warn() { printf '\033[33m%s\033[0m\n' "$*" >&2; }
die() { printf '\033[31m%s\033[0m\n' "$*" >&2; exit 1; }

# 把环境信息写进日志，便于远程排查（终端里变量偶尔会显示成 ?? ）
write_diag() {
  mkdir -p "$SUPPORT_DIR" 2>/dev/null || true
  {
    echo "== $(date '+%Y-%m-%d %H:%M:%S') =="
    echo "uname: $(uname -a 2>/dev/null)"
    echo "arch: $(uname -m 2>/dev/null)"
    if command -v sw_vers >/dev/null 2>&1; then
      echo "macOS: $(sw_vers -productVersion 2>/dev/null) ($(sw_vers -buildVersion 2>/dev/null))"
    fi
    echo "bash: $BASH_VERSION"
    echo "PATH: $(printf '%s' "$PATH" | cut -c1-400)"
    echo "which python3: $(command -v python3 2>/dev/null)"
    echo "python3 --version: $(python3 --version 2>&1)"
    echo "which python3.12: $(command -v python3.12 2>/dev/null)"
    echo "which brew: $(command -v brew 2>/dev/null)"
    echo "project dir: ${SRC_DIR:-}"
    echo "run dir: ${RUN_DIR:-}"
    echo "python bin: ${PY_BIN:-}"
    echo "python id: ${PY_ID:-}"
  } >"$LAUNCH_LOG" 2>&1 || true
}

usage() {
  awk 'NR==1{next} /^# ----------/{exit} /^#/{sub(/^# ?/,""); print; next} {exit}' "${BASH_SOURCE[0]}"
  exit 0
}

# ---------- 解析参数 ----------
FORCE_REINSTALL=0
FORCE_INPLACE=0
FORCE_COPY=0
SKIP_INSTALL=0
INSTALL_PYTHON=0
BOOTSTRAP_PYTHON=0
PASSTHRU=()

for arg in "$@"; do
  case "$arg" in
    --help | -h) usage ;;
    --reinstall) FORCE_REINSTALL=1 ;;
    --copy) FORCE_COPY=1 ;;
    --inplace) FORCE_INPLACE=1 ;;
    --no-install) SKIP_INSTALL=1 ;;
    --install-python) INSTALL_PYTHON=1 ;;
    --bootstrap-python) BOOTSTRAP_PYTHON=1 ;;
    --) ;;
    *) PASSTHRU+=("$arg") ;;
  esac
done

# ---------- 定位脚本真实所在目录 ----------
resolve_dir() {
  target="$1"
  while [ -L "$target" ]; do
    link_dir="$(cd -P "$(dirname "$target")" >/dev/null 2>&1 && pwd)"
    target="$(readlink "$target")"
    case "$target" in
      /*) ;;
      *) target="$link_dir/$target" ;;
    esac
  done
  cd -P "$(dirname "$target")" >/dev/null 2>&1 && pwd
}

SRC_DIR="$(resolve_dir "${BASH_SOURCE[0]}")"
[ -n "$SRC_DIR" ] || die "无法定位脚本所在目录"
[ -f "$SRC_DIR/main.py" ] || die "脚本旁边找不到 main.py，请把 run_macos.sh 放在项目根目录：$SRC_DIR"

# ---------- 挑选 Python 解释器 ----------
py_at_least() {
  "$1" -c "import sys; raise SystemExit(0 if sys.version_info >= ($2, $3) else 1)" >/dev/null 2>&1
}

python_id() {
  "$1" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true
}

PY_BIN=""
PY_ID=""
FOUND_PY3=""
FOUND_PY3_ID=""

# 便携版 Python（由 --bootstrap-python 下载，免管理员权限）
PY_DIST_DIR="$SUPPORT_DIR/python"
PY_DIST_BIN="$PY_DIST_DIR/bin/python3"

pick_python() {
  PY_BIN=""
  if [ -x "$PY_DIST_BIN" ] && py_at_least "$PY_DIST_BIN" 3 10; then
    PY_BIN="$PY_DIST_BIN"
    return 0
  fi
  # 优先 3.10-3.12：项目依赖（onnxruntime / opencv / rapidocr）在这几个版本上轮子最全。
  # 3.13+ 也能跑，但部分依赖会装更新的版本。
  for cand in python3.12 python3.11 python3.10 python3.13 python3.14 \
    /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 /opt/homebrew/bin/python3.10 \
    /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.14 \
    /usr/local/bin/python3.12 /usr/local/bin/python3.11 /usr/local/bin/python3.10 \
    /usr/local/bin/python3.13 /usr/local/bin/python3.14 \
    python3; do
    if command -v "$cand" >/dev/null 2>&1 && py_at_least "$cand" 3 10; then
      PY_BIN="$(command -v "$cand")"
      return 0
    fi
  done
  return 1
}

# 下载官方预编译 Python（python-build-standalone），解压到 ~/Library/Application Support
bootstrap_python() {
  pb_arch="$(uname -m)"
  case "$pb_arch" in
    arm64) pb_target="aarch64-apple-darwin" ;;
    x86_64) pb_target="x86_64-apple-darwin" ;;
    *)
      warn "不支持的 CPU 架构：$pb_arch，无法自动下载 Python。"
      return 1
      ;;
  esac

  pb_ver="${QQFARM_PY_VERSION:-3.12.16}"
  pb_tag="${QQFARM_PY_TAG:-20261201}"
  pb_name="cpython-${pb_ver}+${pb_tag}-${pb_target}-install_only.tar.gz"
  pb_url="https://github.com/astral-sh/python-build-standalone/releases/download/${pb_tag}/${pb_name}"
  pb_tmp="$SUPPORT_DIR/${pb_name}"

  info "下载便携版 Python ${pb_ver} (${pb_target}) ..."
  info "  $pb_url"
  mkdir -p "$SUPPORT_DIR"
  if ! curl -fL --retry 3 --connect-timeout 20 --progress-bar -o "$pb_tmp" "$pb_url"; then
    warn "下载失败，请检查网络，或改用 --install-python / 官方安装包。"
    rm -f "$pb_tmp" 2>/dev/null || true
    return 1
  fi

  case "$PY_DIST_DIR" in
    "$SUPPORT_DIR"/python) rm -rf "$PY_DIST_DIR" ;;
    *) warn "拒绝删除非预期路径：$PY_DIST_DIR"; return 1 ;;
  esac

  if ! tar -xzf "$pb_tmp" -C "$SUPPORT_DIR"; then
    warn "解压失败：$pb_tmp"
    return 1
  fi
  rm -f "$pb_tmp" 2>/dev/null || true

  if [ ! -x "$PY_DIST_BIN" ]; then
    warn "解压后未找到 $PY_DIST_BIN"
    return 1
  fi

  PY_BIN="$PY_DIST_BIN"
  info "便携版 Python 就绪：$PY_BIN"
  return 0
}

pick_python || true

if [ -z "$PY_BIN" ] && [ "$BOOTSTRAP_PYTHON" -eq 1 ]; then
  bootstrap_python || true
  [ -n "$PY_BIN" ] || pick_python || true
fi

if [ -z "$PY_BIN" ] && [ "$INSTALL_PYTHON" -eq 1 ]; then
  if command -v brew >/dev/null 2>&1; then
    info "尝试通过 Homebrew 安装 python@3.12 ..."
    if brew install python@3.12; then
      pick_python || true
    else
      warn "brew install python@3.12 执行失败。"
    fi
  else
    warn "未找到 Homebrew，无法自动安装。"
  fi
fi

if [ -z "$PY_BIN" ]; then
  if command -v python3 >/dev/null 2>&1; then
    FOUND_PY3="$(command -v python3)"
    FOUND_PY3_ID="$(python_id "$FOUND_PY3")"
    [ -n "$FOUND_PY3_ID" ] || FOUND_PY3_ID="unknown"
    warn "检测到 python3 = ${FOUND_PY3} , Python ${FOUND_PY3_ID} , 低于项目要求的 3.10。"
  else
    warn "系统中没有找到任何 python3。"
  fi
  warn "请选择一种方式补齐 Python 3.10+ 后重新执行本脚本："
  warn "  1) 免管理员权限，自动下载便携版: ./run_macos.sh --bootstrap-python"
  warn "  2) 用 Homebrew 安装:             ./run_macos.sh --install-python"
  warn "  3) 官方安装包:                   https://www.python.org/downloads/macos/"
  warn "诊断信息已写入: $LAUNCH_LOG"
  write_diag
  exit 1
fi

PY_ID="$(python_id "$PY_BIN")"
[ -n "$PY_ID" ] || die "无法读取 Python 版本：$PY_BIN"

info "使用解释器：$PY_BIN (Python $PY_ID)"

# ---------- 判断项目所在磁盘是否支持符号链接 ----------
PROBE=""
cleanup() {
  if [ -n "$PROBE" ] && [ -e "$PROBE" ]; then
    rm -f "$PROBE" 2>/dev/null || true
  fi
}
trap cleanup EXIT

dir_supports_symlink() {
  PROBE="$1/.qqfarm_symlink_probe_$$"
  if ln -s "$1" "$PROBE" 2>/dev/null; then
    rm -f "$PROBE" 2>/dev/null || true
    PROBE=""
    return 0
  fi
  PROBE=""
  return 1
}

# ---------- 同步到本地副本 ----------
sync_project() {
  src="$1"
  dst="$2"
  mkdir -p "$dst"
  if command -v rsync >/dev/null 2>&1; then
    rsync -a --delete \
      --exclude '.git/' --exclude '.venv/' --exclude 'venv/' \
      --exclude '__pycache__/' --exclude '*.pyc' \
      --exclude '.pytest_cache/' --exclude 'dist/' --exclude 'build/' \
      --exclude '.DS_Store' \
      "$src"/ "$dst"/
  else
    (
      cd "$src" && tar -cf - \
        --exclude='.git' --exclude='.venv' --exclude='__pycache__' \
        --exclude='*.pyc' --exclude='.pytest_cache' --exclude='dist' --exclude='build' .
    ) | (cd "$dst" && tar -xf -)
  fi
}

RUN_DIR="$SRC_DIR"
NEED_COPY=0

if [ "$FORCE_INPLACE" -eq 1 ]; then
  NEED_COPY=0
elif [ "$FORCE_COPY" -eq 1 ] && [ "$SRC_DIR" != "$LOCAL_APP_DIR" ]; then
  NEED_COPY=1
elif [ "$SRC_DIR" != "$LOCAL_APP_DIR" ]; then
  case "$SRC_DIR" in
    /Volumes/*) NEED_COPY=1 ;;
  esac
  if [ "$NEED_COPY" -eq 0 ] && ! dir_supports_symlink "$SRC_DIR"; then
    NEED_COPY=1
  fi
fi

if [ "$NEED_COPY" -eq 1 ]; then
  info "[0/3] 检测到项目位于共享卷（不支持符号链接），先同步到本地副本..."
  info "      源目录: $SRC_DIR"
  info "      目标:   $LOCAL_APP_DIR"
  sync_project "$SRC_DIR" "$LOCAL_APP_DIR"
  RUN_DIR="$LOCAL_APP_DIR"
fi

write_diag

# ---------- 虚拟环境 ----------
venv_python() {
  if [ -x "$VENV_DIR/bin/python" ]; then
    printf '%s\n' "$VENV_DIR/bin/python"
  elif [ -x "$VENV_DIR/Scripts/python.exe" ]; then
    printf '%s\n' "$VENV_DIR/Scripts/python.exe"
  else
    return 1
  fi
}

if [ "$FORCE_REINSTALL" -eq 1 ]; then
  case "$VENV_DIR" in
    "$SUPPORT_DIR"/venv) rm -rf "$VENV_DIR" ;;
    *) die "拒绝删除非预期路径：$VENV_DIR" ;;
  esac
fi

FIRST_RUN=0
VPY="$(venv_python || true)"
if [ -n "$VPY" ] && [ -f "$VERSION_MARKER" ] && [ "$(cat "$VERSION_MARKER")" = "$PY_ID" ]; then
  info "[1/3] 复用虚拟环境：$VENV_DIR (Python $PY_ID)"
else
  info "[1/3] 创建虚拟环境：$VENV_DIR (Python $PY_ID)"
  mkdir -p "$SUPPORT_DIR"
  rm -rf "$VENV_DIR"
  if ! "$PY_BIN" -m venv --copies "$VENV_DIR" >"$VENV_LOG" 2>&1; then
    warn "--copies 模式失败，回退到默认模式重试..."
    if ! "$PY_BIN" -m venv "$VENV_DIR" >>"$VENV_LOG" 2>&1; then
      warn "创建虚拟环境失败，日志：$VENV_LOG"
      tail -n 20 "$VENV_LOG" >&2 || true
      die "请安装 Python 3.10+ 后重试（brew install python@3.12）"
    fi
  fi
  printf '%s' "$PY_ID" >"$VERSION_MARKER"
  FIRST_RUN=1
  VPY="$(venv_python || true)"
fi

[ -n "$VPY" ] || die "虚拟环境不可用：$VENV_DIR 下找不到 python 解释器"

# ---------- 安装依赖 ----------
export PIP_DISABLE_PIP_VERSION_CHECK=1

if [ "$SKIP_INSTALL" -eq 1 ]; then
  info "[2/3] 跳过依赖安装（--no-install）"
else
  info "[2/3] 安装/校验依赖..."
  "$VPY" -m pip install --upgrade pip >/dev/null 2>&1 || warn "pip 自升级失败，继续使用当前版本"
  if ! "$VPY" -m pip install -r "$RUN_DIR/requirements.txt"; then
    warn "依赖安装失败。可手动重试："
    warn "  $VPY -m pip install -r \"$RUN_DIR/requirements.txt\""
    warn "  $VPY -m pip install -r \"$RUN_DIR/requirements.txt\" -i https://pypi.org/simple"
    warn "若报 'No matching distribution found'（常见于解释器过新，例如 Python 3.14 没有 onnxruntime 旧版轮子）："
    warn "  ./run_macos.sh --bootstrap-python    # 换用便携版 Python 3.12 重新建环境"
    exit 1
  fi
fi

# ---------- 启动 ----------
info "[3/3] 启动 QQFarmCopilot（工作目录：$RUN_DIR）"

if [ "$FIRST_RUN" -eq 1 ]; then
  warn "首次运行提示：请在「系统设置 → 隐私与安全性 → 辅助功能」中为终端授权，否则无法控制游戏窗口。"
fi

cd "$RUN_DIR"
exec "$VPY" main.py ${PASSTHRU[@]+"${PASSTHRU[@]}"}
