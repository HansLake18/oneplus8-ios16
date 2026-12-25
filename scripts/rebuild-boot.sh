#!/bin/sh
# 用法: sh scripts/rebuild-boot.sh <实例号>
# 只重打 payload FAT 与 boot 镜像（内核沿用 ios16/out/kernel.macho，不重编内核）。
# 适用于只改 ios16/out/unixnu.toml 里 boot-args 的场景。
set -e
N="$1"
if [ -z "$N" ]; then
	echo "usage: $0 <inst-number>" >&2
	exit 1
fi
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ"
PY="${PYTHON:-python3}"
MBOOTIMG="${MBOOTIMG:-$PROJ/UniXNU/Resources/Scripts/mkbootimg.py}"

echo "== payload =="
"$PY" scripts/make-payload-fat.py --out ios16/out/payload.img \
	--toml ios16/out/unixnu.toml \
	--kernel ios16/out/kernel.macho \
	--adt ios16/out/adt-instantnoodle.dtb
"$PY" scripts/verify-payload-fat.py ios16/out/payload.img

echo "== boot img =="
cd ios16
"$PY" "$MBOOTIMG" \
	--kernel out/kernel-shim-fv-inst.bin \
	--ramdisk out/payload.img \
	--dtb out/instantnoodle-live.dtb \
	--header_version 2 --pagesize 4096 --base 0 \
	--kernel_offset 0x8000 --ramdisk_offset 0x1000000 \
	--tags_offset 0x100 --dtb_offset 0x1f00000 \
	--output "out/boot-instantnoodle-inst$N.img"
ls -l "out/boot-instantnoodle-inst$N.img" | awk '{print "IMGSIZE="$5}'
shasum -a 256 "out/boot-instantnoodle-inst$N.img" | cut -c1-16
cp "out/boot-instantnoodle-inst$N.img" "out/boot-current.img"
echo DONE
