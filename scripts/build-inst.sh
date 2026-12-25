#!/bin/sh
# 用法: sh scripts/build-inst.sh <实例号>
# 固化构建流水线：Wi-Fi ath11k.o + QCA6390 固件汇编 -> xnu 增量编译 -> prelink（合 donor kernelcache）
# -> donor kext 补丁 -> payload FAT32 -> mkbootimg 打包 boot 镜像。
# 需自备（不随仓库分发）：ios16/xnu 源码树、donor20H392/kcache.arm64、
#   ios16/out/{unixnu.toml,adt-instantnoodle.dtb,kernel-shim-fv-inst.bin,instantnoodle-live.dtb}、
#   work/wifi-build/out/ath11k.o、UniXNU 的 mkbootimg.py（MBOOTIMG 指定）。
set -e
N="$1"
if [ -z "$N" ]; then
	echo "usage: $0 <inst-number>" >&2
	exit 1
fi
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ"
PY="${PYTHON:-python3}"
# mkbootimg.py 来自 UniXNU 仓库（本地放在 <项目>/UniXNU 或用环境变量 MBOOTIMG 指定）
MBOOTIMG="${MBOOTIMG:-$PROJ/UniXNU/Resources/Scripts/mkbootimg.py}"

# 所有中间产物与日志都落在项目内：buildenv/tmp 与 logs/build
WORK=buildenv/tmp
mkdir -p "$WORK" logs/build
rm -f "$WORK/prelink-out$N.kernel" "$WORK/prelink-out$N.json"
# Wi-Fi: prebuilt ath11k.o (work/wifi-build) + QCA6390 firmware blob (assembled from local vendor firmware)
mkdir -p "$WORK/wifi-extra"
xcrun clang -target arm64-apple-ios16.5 -c ios16/xnu/bsd/dev/kebab_wifi/lmi_wifi_fw.S -o "$WORK/wifi-extra/lmi_wifi_fw_blob.o"
export KB_EXTRA_OBJS="$PWD/work/wifi-build/out/ath11k.o $PWD/$WORK/wifi-extra/lmi_wifi_fw_blob.o"
echo "== build =="
BUILD_SDK=iphoneos BUILD_JOBS=6 scripts/build-ios16-run.sh > "logs/build/kb_inst$N.log" 2>&1

echo "== prelink =="
"$PY" analysis/prelink/emit_prelink.py \
	--kernel ios16/xnu/BUILD/obj/RELEASE_ARM64_KEBAB/mach.release.kebab.unstripped \
	--prelinked "donor20H392/kcache.arm64" \
	--root com.apple.filesystems.apfs \
	--root com.apple.driver.AppleMobileFileIntegrity \
	--root com.apple.AppleFSCompression.AppleFSCompressionTypeZlib \
	--root com.apple.iokit.IOMobileGraphicsFamily \
	--root com.apple.driver.AppleMobileDispH10P \
	--root com.apple.security.sandbox \
	--root com.apple.filesystems.hfs.kext \
	--root com.apple.iokit.IOHIDFamily \
	--slide=-0x1effcdc8000 \
	--output "$WORK/prelink-out$N.kernel"

echo "== ctors =="
"$PY" analysis/prelink/gen_kebab_ctors.py \
	--kernel "$WORK/prelink-out$N.kernel" \
	--prelink-json "$WORK/prelink-out$N.json" \
	--out ios16/xnu/libkern/kebab_prelink_ctors.h

echo "== payload =="
cp "$WORK/prelink-out$N.kernel" ios16/out/kernel.macho
# Donor kexts live in __PLK_TEXT_EXEC of this image; apply the workaround
# list before the payload is sealed (release kernels cannot write text at
# runtime, so this is the only place the bytes can change).
"$PY" scripts/patch-donor.py \
	ios16/out/kernel.macho scripts/donor-patches.txt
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
shasum -a 256 "out/boot-current.img" | cut -c1-16
echo DONE
