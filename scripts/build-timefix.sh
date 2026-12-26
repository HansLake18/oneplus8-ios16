#!/bin/sh
# 编译+签名 timefix.dylib（注入 configd：NTP 对时）并生成 kebab_timefix_image.h。
# 前提：tools/timefix_dylib.c（自研源码，自备，不随仓库分发）；需 Xcode iOS SDK。
set -e
cd "$(dirname "$0")/.."
RAW=buildenv/tmp/timefix.raw.dylib
OUT=buildenv/tmp/timefix.dylib
HDR=ios16/xnu/bsd/kern/kebab_timefix_image.h
xcrun --sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -O2 \
	-x objective-c -dynamiclib -fno-stack-protector -D_FORTIFY_SOURCE=0 \
	-Wl,-not_for_dyld_shared_cache -Wl,-undefined,dynamic_lookup \
	-Wl,-install_name,/usr/lib/libtimefix.dylib \
	-o "$RAW" tools/timefix_dylib.c -lobjc
cp "$RAW" "$OUT"
codesign -s - -f -i kebab.timefix --pagesize 4096 "$OUT"
python3 - "$OUT" "$HDR" <<'PY'
import sys
src, dst = sys.argv[1], sys.argv[2]
data = open(src, 'rb').read()
lines = ["/* generated from %s (%d bytes) - injected into configd */" % (src, len(data)),
         "static const unsigned char kebab_timefix_image[] = {"]
for i in range(0, len(data), 12):
    lines.append("\t" + ",".join("0x%02x" % b for b in data[i:i+12]) + ",")
lines.append("};")
lines.append("#define KEBAB_TIMEFIX_IMAGE_LEN %d" % len(data))
open(dst, 'w').write("\n".join(lines) + "\n")
print("wrote %s (%d bytes)" % (dst, len(data)))
PY
