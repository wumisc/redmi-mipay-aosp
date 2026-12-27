#!/usr/bin/env bash
# 纯 JVM 单元测试：HyperOS 按应用兼容 profile 判定（不需要 Android 设备）。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/build/test-hyperos-profile"
rm -rf "$OUT"
mkdir -p "$OUT"
JAVAC="${JAVAC:-/home/user/tools/jdk/bin/javac}"
JAVA="${JAVA:-/home/user/tools/jdk/bin/java}"
if [ ! -x "$JAVAC" ]; then JAVAC="javac"; fi
if [ ! -x "$JAVA" ]; then JAVA="java"; fi
"$JAVAC" -encoding UTF-8 -source 11 -target 11 -d "$OUT" \
  "$ROOT/lsposed-src/src/io/github/wumisc/xiaomiport/HyperOsCompatProfile.java" \
  "$ROOT/lsposed-src/test/io/github/wumisc/xiaomiport/HyperOsCompatProfileTest.java"
"$JAVA" -cp "$OUT" io.github.wumisc.xiaomiport.HyperOsCompatProfileTest