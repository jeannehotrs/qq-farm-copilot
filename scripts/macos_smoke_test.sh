#!/usr/bin/env bash
# macOS .app 构建产物结构校验（不启动 GUI）。
set -euo pipefail

APP="${1:-dist/QQFarmCopilot.app}"

if [ ! -d "$APP" ]; then
  echo "smoke test failed: app bundle not found: $APP" >&2
  exit 1
fi

INFO="$APP/Contents/Info.plist"
BIN="$APP/Contents/MacOS/QQFarmCopilot"

[ -f "$INFO" ] || { echo "smoke test failed: missing Info.plist" >&2; exit 1; }
[ -x "$BIN" ] || { echo "smoke test failed: missing executable" >&2; exit 1; }

plutil -lint "$INFO" >/dev/null

BUNDLE_ID=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$INFO" 2>/dev/null || true)
[ "$BUNDLE_ID" = "com.qqfarm.copilot" ] || {
  echo "smoke test failed: unexpected bundle identifier: $BUNDLE_ID" >&2
  exit 1
}

[ -d "$APP/Contents/Resources" ] || { echo "smoke test failed: missing Resources" >&2; exit 1; }

echo "smoke test passed: $APP (bundle id=$BUNDLE_ID)"
