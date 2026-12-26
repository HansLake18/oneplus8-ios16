#!/bin/sh
# Build the wfprobe dylib injected into Preferences (Settings.app) and regenerate
# ios16/xnu/bsd/kern/kebab_wfprobe_image.h. Recipe validated in inst1021/1022:
# LC_DYLD_INFO_ONLY (classic bind/rebase), __TEXT,__init_offsets ctor, ad-hoc codesign.
# 前提：tools/wfprobe_dylib.c（自研源码，自备，不随仓库分发）；需 Xcode iOS SDK。
set -e
cd "$(dirname "$0")/.."
RAW=buildenv/tmp/wfprobe.raw.dylib
OUT=buildenv/tmp/wfprobe.dylib
HDR=ios16/xnu/bsd/kern/kebab_wfprobe_image.h

xcrun --sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -O0 \
	-x objective-c -dynamiclib -fno-objc-arc -fno-stack-protector \
	-D_FORTIFY_SOURCE=0 \
	-Wl,-not_for_dyld_shared_cache -Wl,-undefined,dynamic_lookup \
	-Wl,-install_name,/usr/lib/libwfprobe.dylib \
	-o "$RAW" tools/wfprobe_dylib.c -lobjc -framework CoreFoundation
cp "$RAW" "$OUT"
codesign -s - -f -i kebab.wfprobe --pagesize 4096 "$OUT"

python3 - "$OUT" "$HDR" <<'EOF'
import sys
src, dst = sys.argv[1], sys.argv[2]
data = open(src, 'rb').read()
lines = ["/* generated from %s (%d bytes) — injected into Preferences */" % (src, len(data)),
         "static const unsigned char kebab_wfprobe_image[] = {"]
for i in range(0, len(data), 12):
    chunk = data[i:i+12]
    lines.append("\t" + ",".join("0x%02x" % b for b in chunk) + ",")
lines.append("};")
lines.append("#define KEBAB_WFPROBE_IMAGE_LEN %d" % len(data))
open(dst, 'w').write("\n".join(lines) + "\n")
print("wrote %s (%d bytes)" % (dst, len(data)))
EOF
