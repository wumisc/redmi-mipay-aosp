#!/usr/bin/env bash
# ==========================================================
# 打包 Magisk / KernelSU 模块
# 用法：
#   bash tools/build-module.sh [staging]
#   staging（可选）里若有 module/system/... 会先合并进模块再打包
# ==========================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
STAGING="${1:-}"
BUILD="$ROOT/build/module"
DIST="$ROOT/dist"

rm -rf "$BUILD"
mkdir -p "$BUILD" "$DIST"
cp -a "$ROOT/module/." "$BUILD/"

if [ -n "$STAGING" ] && [ -d "$STAGING/module/system" ]; then
  mkdir -p "$BUILD/system"
  cp -a "$STAGING/module/system/." "$BUILD/system/"
  echo "-- 已合并 $STAGING/module/system"
fi

VERSION="$(grep -E '^version=' "$BUILD/module.prop" | cut -d= -f2)"
ZIP="$DIST/redmi-mipay-aosp-poc-${VERSION}.zip"
rm -f "$ZIP"
( cd "$BUILD" && zip -r -y -9 "$ZIP" . >/dev/null )

echo "模块已生成: $ZIP"
echo "模块内容："
( cd "$BUILD" && { find . -maxdepth 5 -not -name '.DS_Store' | sort | sed 's#^\./#  #' | head -60 || true; } )