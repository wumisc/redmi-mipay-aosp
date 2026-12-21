#!/usr/bin/env bash
# ==========================================================
# 小米智能卡移植 · Phase 1 国行 HyperOS 资产提取
#
# 用法：
#   bash tools/extract-stock-pay.sh <国行全量包.zip|payload.bin> [输出目录，默认 staging]
# 可选环境变量：
#   PARTITIONS="product,system_ext"     要解的分区（逗号分隔；要 framework jar 时加 system）
#   PDG=/path/to/payload-dumper-go      手动指定 payload-dumper-go
#
# 依赖：unzip、curl、file
#   - erofs 镜像：fsck.erofs（apt install erofs-utils）
#   - ext4 镜像：debugfs（apt install e2fsprogs）或 root + mount -o loop
# ==========================================================
set -euo pipefail

ROM="${1:-}"
OUT="${2:-staging}"
PARTITIONS="${PARTITIONS:-product,system_ext}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS_BIN="$SCRIPT_DIR/bin"
WORK="$OUT/_work"
EXTRACTED="$WORK/extracted"
MOD_SYSTEM="$OUT/module/system"

if [ -z "$ROM" ] || [ ! -e "$ROM" ]; then
  echo "用法: bash $0 <国行全量包.zip|payload.bin> [输出目录]"
  exit 1
fi

mkdir -p "$TOOLS_BIN" "$WORK" "$EXTRACTED" "$MOD_SYSTEM"
REPORT="$OUT/EXTRACT_REPORT.txt"
: > "$REPORT"
log() { echo "$@" | tee -a "$REPORT"; }

log "== 提取任务 =="
log "输入: $(realpath "$ROM")"
log "分区: $PARTITIONS"
log "输出: $(realpath "$OUT")"

# ---------- 1. 拿到 payload.bin ----------
if [ "$(basename "$ROM")" = "payload.bin" ]; then
  cp -f "$ROM" "$WORK/payload.bin"
else
  if ! command -v unzip >/dev/null 2>&1; then
    echo "缺少 unzip，请先安装"; exit 1
  fi
  log "-- 从 ROM zip 中提取 payload.bin"
  unzip -o -j "$ROM" payload.bin -d "$WORK" >/dev/null || {
    echo "ROM 包里没有 payload.bin（可能是老式卡刷包或 fastboot 包），请换完整 OTA zip"; exit 1; }
fi

# ---------- 2. payload-dumper-go ----------
PDG="${PDG:-}"
if [ -z "$PDG" ]; then
  if command -v payload-dumper-go >/dev/null 2>&1; then
    PDG="$(command -v payload-dumper-go)"
  elif [ -x "$TOOLS_BIN/payload-dumper-go" ]; then
    PDG="$TOOLS_BIN/payload-dumper-go"
  else
    log "-- 下载 payload-dumper-go 1.3.0"
    URL="https://github.com/ssut/payload-dumper-go/releases/download/1.3.0/payload-dumper-go_1.3.0_linux_amd64.tar.gz"
    curl -fsSL --retry 2 -o "$TOOLS_BIN/pdg.tar.gz" "$URL"
    tar -xzf "$TOOLS_BIN/pdg.tar.gz" -C "$TOOLS_BIN"
    rm -f "$TOOLS_BIN/pdg.tar.gz"
    PDG="$TOOLS_BIN/payload-dumper-go"
  fi
fi
[ -x "$PDG" ] || { echo "payload-dumper-go 不可用"; exit 1; }

log "-- 解包 payload.bin（$PARTITIONS）"
"$PDG" -o "$EXTRACTED" -p "$PARTITIONS" "$WORK/payload.bin" >/dev/null

# ---------- 3. 解镜像 ----------
extract_image() {
  local img="$1" dest="$2"
  local ftype
  ftype=$(file -b "$img" 2>/dev/null || echo "")
  mkdir -p "$dest"
  case "$ftype" in
    *EROFS*|*erofs*)
      if command -v fsck.erofs >/dev/null 2>&1; then
        log "   erofs -> fsck.erofs"
        fsck.erofs --extract="$dest" "$img" >/dev/null
      else
        log "   ! 缺少 fsck.erofs（apt install erofs-utils），无法解 $(basename "$img")"
        return 1
      fi
      ;;
    *ext4*|*ext2*|*ext3*)
      if command -v debugfs >/dev/null 2>&1; then
        log "   ext4 -> debugfs rdump"
        debugfs -R "rdump / $dest" "$img" >/dev/null 2>&1
      elif [ "$(id -u)" = "0" ]; then
        log "   ext4 -> mount -o loop"
        mount -o loop,ro "$img" "$dest"
      else
        log "   ! 缺少 debugfs 且非 root，无法解 $(basename "$img")"
        return 1
      fi
      ;;
    *)
      log "   ! 无法识别的镜像类型: $(basename "$img") ($ftype)"
      return 1
      ;;
  esac
}

for img in "$EXTRACTED"/*.img; do
  [ -e "$img" ] || continue
  name="$(basename "$img" .img)"
  log "-- 解分区 $name"
  extract_image "$img" "$EXTRACTED/$name" || true
done

# ---------- 4. 收集目标目录 ----------
log ""
log "-- 扫描目标组件目录"
mapfile -t FOUND < <(find "$EXTRACTED" -type d \( \
    -name 'MITSMClient' -o -name 'MINextPay' -o -name 'MINextpay' \
    -o -name 'UPTsmService' -o -name 'TSMClient' -o -name 'NextPay' \
    -o -name 'Mipay' -o -name 'MIpay' -o -name 'Nfc_st' -o -name 'NfcNci' \) 2>/dev/null | sort)

if [ "${#FOUND[@]}" -eq 0 ]; then
  log "!! 没有找到任何目标目录；确认解包成功，或该包不是国行 HyperOS 全量包"
fi

for d in "${FOUND[@]}"; do
  rel="${d#"$EXTRACTED"/}"
  # 去掉第一层的分区名，得到 product/app/xxx 这类路径
  sub="${rel#*/}"
  target="$MOD_SYSTEM/$sub"
  mkdir -p "$(dirname "$target")"
  rm -rf "$target"
  cp -a "$d" "$target"
  log "   + $sub"
done

# ---------- 5. NFC / 银联原生库 ----------
log ""
log "-- 扫描原生库"
find "$EXTRACTED" -type f \( -name 'libstnfc_nci_jni.so' -o -name 'libentryexpro.so' -o -name 'libuptsmaddonmi.so' \) 2>/dev/null | while read -r f; do
  base="$(basename "$f")"
  case "$base" in
    libstnfc_nci_jni.so)
      mkdir -p "$MOD_SYSTEM/system_ext/lib64"
      cp -f "$f" "$MOD_SYSTEM/system_ext/lib64/$base"
      log "   + system_ext/lib64/$base"
      ;;
    *)
      mkdir -p "$MOD_SYSTEM/system/lib64"
      cp -f "$f" "$MOD_SYSTEM/system/lib64/$base"
      log "   + system/lib64/$base"
      ;;
  esac
done

# ---------- 6. 摘要 ----------
log ""
log "== 提取结果摘要 =="
if [ -d "$MOD_SYSTEM" ]; then
  find "$MOD_SYSTEM" -maxdepth 4 -type d 2>/dev/null | sed "s#$OUT/module/#   #" | sort
fi
log ""
log "下一步："
log "  1) 用 apksigner / apktool 核对 MITSMClient.apk 与 com.android.nfc 的签名是否一致"
log "  2) 用 jadx 扫 MITSMClient 与 com.android.nfc 的 miui.* / miuix.* 依赖（Phase 2）"
log "  3) 把 staging/module 内容合入 module/ 后执行 bash tools/build-module.sh staging"
log ""
log "报告已写入: $REPORT"