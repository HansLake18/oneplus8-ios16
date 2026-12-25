#!/bin/sh
# 编译并签名 HKAudio.driver（AudioServerPlugIn，写 /dev/hk-audio，参考 HackiOS audio_plugin.c）。
# 用法：sh scripts/build-hkaudio.sh
# 前提：userland/hkaudio/{audio_plugin.c,Info.plist} 为自研用户态源码，需自行提供。
set -eu

PROJ="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJ"
SDK=$(ls -d /Applications/Xcode.app/Contents/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS*.sdk 2>/dev/null | sort -V | tail -1)
OUT=buildenv/tmp/hkaudio-deploy/HKAudio.driver

[ -d "$SDK" ] || { echo "缺少 SDK：$SDK" >&2; exit 1; }

mkdir -p "$OUT"
echo "== compiling HKAudio"
xcrun clang -target arm64-apple-ios16.0 -isysroot "$SDK" -O2 -Wall \
	-bundle -framework CoreFoundation \
	-o "$OUT/HKAudio" userland/hkaudio/audio_plugin.c
cp userland/hkaudio/Info.plist "$OUT/Info.plist"

echo "== signing"
codesign -s - -f -i com.kebab.audio --pagesize 4096 "$OUT/HKAudio"
codesign -s - -f "$OUT"
codesign -dv "$OUT" 2>&1 | head -5
ls -l "$OUT"
echo "== done"
