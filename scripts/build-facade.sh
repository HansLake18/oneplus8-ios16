#!/bin/bash
# 重新编译并签名 libkebabmetal_facade.dylib（backboardd/SpringBoard 里的 Metal 设备来源）。
# 用法：sh scripts/build-facade.sh
# 前提：buildenv/tmp/amobjc/{frontend,pm4}.o 与 work/gpu/kebabmetal Rust 静态库（自备，不随仓库分发）。
set -eu

PROJ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ"
SDK=$(ls -d /Applications/Xcode.app/Contents/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS*.sdk 2>/dev/null | sort -V | tail -1)
OBJ=buildenv/tmp/amobjc
OUT=buildenv/tmp/libkebabmetal_facade.dylib
LIB=work/gpu/kebabmetal/target/aarch64-apple-ios/release/libkebabmetal.a

[ -d "$SDK" ] || { echo "缺少 SDK：$SDK" >&2; exit 1; }
[ -f "$LIB" ] || { echo "缺少 $LIB" >&2; exit 1; }

echo "== compiling facade.o"
xcrun clang -target arm64-apple-ios16.0 -isysroot "$SDK" -O1 -fobjc-arc \
	-Wno-deprecated-declarations -c tools/metal_facade.m -o "$OBJ/facade.o"

echo "== linking"
xcrun clang++ -target arm64-apple-ios16.0 -isysroot "$SDK" \
	-dynamiclib -install_name /usr/lib/libkebabmetal_facade.dylib \
	-Wl,-not_for_dyld_shared_cache -Wl,-undefined,dynamic_lookup \
	-o "$OUT" "$OBJ/facade.o" "$OBJ/frontend.o" "$OBJ/pm4.o" \
	"$LIB" -lobjc -framework Foundation -framework Metal -framework IOSurface \
	-framework IOKit -framework CoreFoundation

echo "== signing"
codesign -s - -f -i kebab.facade --pagesize 4096 "$OUT"
ls -l "$OUT"
echo "== done"
