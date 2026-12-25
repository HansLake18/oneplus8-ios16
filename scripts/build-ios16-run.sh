#!/bin/bash
# Single build invocation for the iOS 16.7.16 / kebab kernel (no disk writes).
#   BUILD_SDK=iphoneos|macosx   BUILD_JOBS=N
# 工具与临时文件全部来自项目内 buildenv/，不依赖宿主 /tmp。
# 依赖：buildenv/bin/{xcrun-shim,iig-fix,ios-clang,ios-clang++}、
#       XNUDEPS 指向 xnu 私有头/AvailabilityVersions（默认 <项目>/../hackios-xnu-kernel/xnu-deps）。
set -u
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
BUILDENV="$PROJ/buildenv"
cd "$PROJ/ios16/xnu" || exit 1
export FAKEROOT_DIR="$BUILDENV/fakeroot"
export TMPDIR="$BUILDENV/tmp"
export XNUDEPS="${XNUDEPS:-$PROJ/../hackios-xnu-kernel/xnu-deps}"
export XNU_AVAILABILITY_PL="$XNUDEPS/AvailabilityVersions/availability.pl"
SDK=${BUILD_SDK:-iphoneos}
if [ "$SDK" = macosx ]; then
  XCR=/usr/bin/xcrun
else
  XCR="$BUILDENV/bin/xcrun-shim"
fi
exec make -j"${BUILD_JOBS:-6}" \
  SDKROOT="$SDK" XCRUN="$XCR" IIG="$BUILDENV/bin/iig-fix" \
  ARCH_CONFIGS=ARM64 MACHINE_CONFIGS=KEBAB KERNEL_CONFIGS=RELEASE \
  ARCH_STRING_FOR_CURRENT_MACHINE_CONFIG=arm64 \
  ARM64_PLKSEG_ADDR=0xfffffe0003004000 ARM64_LINK_ADDR=0xfffffe0006004000 \
  BUILD_WERROR=0 BUILD_LTO=0 DO_CTFMERGE=0 LOGCOLORS=n \
  CC="$BUILDENV/bin/ios-clang" CXX="$BUILDENV/bin/ios-clang++" \
  "MACHINE_FLAGS_ARM64_KEBAB=-DARM64_BOARD_CONFIG_KEBAB -D__ARM_16K_PG__ -DKEBAB -march=armv8.2-a+lse" \
  "KB_EXTRA_OBJS=${KB_EXTRA_OBJS:-}"
