#!/bin/sh
# 一键还原到 2026-12-25 收尾状态（从 HackiOS 成品包 / 氧 11 / 任意状态恢复）：
#   ColorOS 13.1.0.190 启动链固件（两槽，17 个必需分区）→ vbmeta 关校验（两槽）
#   → boot_a/boot_b（默认 inst1020：QCA6390 Wi-Fi 驱动 + 电池 + 显示/背光/音频/按键全在内）
#   → userdata（默认 651f-wififix3.simg：iOS rootfs + Turnip + metal_facade + 音频 HAL + 自带 App 补齐 + Wi-Fi 修复）
#
# 用法：手机进 bootloader fastboot 后，sh tools/restore-ios-20261221.sh [boot.img] [userdata.simg]
#   默认 boot：ios16/out/boot-instantnoodle-inst1020.img（sha16 5873fad5ece3b902，2026-12-25 22:29）
#   默认 userdata：ios16/rootfs/651f-wififix3.simg（2026-12-25 12:08）
#   回退到上一版内核：sh tools/restore-ios-20261221.sh ios16/out/boot-instantnoodle-inst1008.img
#   只换 userdata：    sh tools/restore-ios-20261221.sh "" ios16/rootfs/651f-wififix2.simg
#
# 说明：2026-12-25 更新。默认镜像从旧的 inst933 + 651f-hkaudio.simg 换成当前现役
#   inst1020 + 651f-wififix3.simg；还原流程（A/B/C 三阶段）未变。
#   ADT（ios16/out/adt-instantnoodle.dtb，chip-id 全零）与 boot-args（ios16/out/unixnu.toml）
#   已随 boot 镜像打包，无需单独刷写；不要把非零 chip-id 写回 ADT（会导致 CA surface 黑屏卡控制台）。
#
# 注意：本仓库不包含任何镜像与固件。运行前需自备：
#   ios16/out/boot-instantnoodle-inst*.img、ios16/rootfs/*.simg、
#   firmware/oneplus8固件13.1.0.190CN01F.74/*、tools/platform-tools/fastboot。
#   脚本按自身所在目录的上一级作为项目根目录（PROJ）。
#
# 实测出来的硬规矩（2026-12-21、2026-12-22 两次真机还原成功）：
#   * bootloader fastboot（is-userspace:no）拒绝刷关键分区（xbl/abl/tz/dtbo…）
#     → 关键分区必须在 fastbootd（is-userspace:yes）里刷；
#   * fastbootd 里 modem_a/b 的 partition-size=0（modem 在独立 LUN），会报
#     "No such file or directory" → modem 只能回 bootloader fastboot 里刷；
#   * fastbootd 能不能起来取决于 recovery 与 dtbo 同版本：在 bootloader 里先刷 13.1
#     recovery 而 dtbo 还是氧 11，会报 "Failed to boot into userspace fastboot"
#     → 所以 recovery 与 dtbo 要放到 fastbootd 阶段一起刷。
#
# 前提：项目目录完整。不动 super 动态分区（本 iOS 线不读）。
set -u

PROJ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ" || exit 1
FB=tools/platform-tools/fastboot
FW=firmware/oneplus8固件13.1.0.190CN01F.74
BOOT="${1:-ios16/out/boot-instantnoodle-inst1020.img}"
USERDATA="${2:-ios16/rootfs/651f-wififix3.simg}"

[ -x "$FB" ] || { echo "缺少 fastboot：$FB"; exit 1; }
[ -f "$BOOT" ] || { echo "缺少 $BOOT"; exit 1; }
[ -f "$USERDATA" ] || { echo "缺少 $USERDATA"; exit 1; }
[ -f "$FW/vbmeta.img" ] || { echo "缺少 $FW/vbmeta.img"; exit 1; }
$FB devices 2>/dev/null | grep -q fastboot || { echo "手机不在 fastboot"; exit 1; }

userspace() { $FB getvar is-userspace 2>&1 | tr -d '\r' | sed -n 's/^is-userspace: *//p' | head -1; }

flash() { # flash <partition> <file>
	if $FB flash "$1" "$2" >/dev/null 2>&1; then
		echo "  OKAY  $1"
		return 0
	fi
	echo "  FAIL  $1"
	return 1
}

# ---------------------------------------------------------------- 阶段 A：bootloader
if [ "$(userspace)" != "no" ]; then
	echo "请先让手机进 bootloader fastboot（关机后按住电源+音量上+音量下）"; exit 2
fi
echo "== A/3 bootloader fastboot：modem + vbmeta + boot（两槽）"
for s in a b; do
	flash modem_$s "$FW/modem.img" || exit 1
done
for s in a b; do
	$FB --disable-verity --disable-verification flash vbmeta_$s "$FW/vbmeta.img" >/dev/null 2>&1 \
		&& echo "  OKAY  vbmeta_$s (disable-verity/verification)" || { echo "  FAIL  vbmeta_$s"; exit 1; }
	flash vbmeta_system_$s "$FW/vbmeta_system.img" || exit 1
done
for s in a b; do
	flash boot_$s "$BOOT" || exit 1
done

# ---------------------------------------------------------------- 阶段 B：进 fastbootd
echo "== B/3 进入 fastbootd（用户态 fastboot）"
$FB reboot fastboot >/dev/null 2>&1 || true
ok=
for i in $(seq 1 24); do
	sleep 5
	if [ "$(userspace)" = "yes" ]; then ok=1; break; fi
done
if [ -z "$ok" ]; then
	echo "  fastbootd 未起来：检查 recovery/dtbo 是否同版本；可先回 bootloader 重试，或手动进 recovery 再进 fastbootd"
	exit 1
fi
echo "  fastbootd ready"

# ---------------------------------------------------------------- 阶段 C：fastbootd
echo "== C/3 fastbootd：关键分区固件 + recovery/dtbo + boot + userdata（两槽）"
# recovery 与 dtbo 同版本一起刷，保证后续还能进 fastbootd
for p in recovery dtbo xbl xbl_config abl aop bluetooth cmnlib cmnlib64 devcfg dsp hyp imagefv keymaster qupfw storsec tz; do
	for s in a b; do
		flash ${p}_$s "$FW/$p.img" || exit 1
	done
done
for s in a b; do
	flash boot_$s "$BOOT" || exit 1
done
echo "  刷 userdata（$USERDATA，约 9 GB，需要几分钟）"
$FB flash userdata "$USERDATA" || { echo "  FAIL userdata（USB 掉链可拔插重进 fastboot 后单独重刷 userdata）"; exit 1; }
echo "== 完成：长按电源约 10 秒关机，再按电源键开机；用 logs/serial-stamp.py 抓串口看是否到桌面"
