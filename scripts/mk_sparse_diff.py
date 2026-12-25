#!/usr/bin/env python3
"""只把两个 raw 镜像之间“有差异”的块打成 AOSP sparse（其余为 DONT_CARE）。

用途：往 userdata 刷根卷时，避免整 11 GB 重写，只写真正改过的块。
用法: mk_sparse_diff.py <pristine.img> <new.img> <out.simg> [blk] [gap]
  gap: 两个差异块之间间隔小于 gap 个块时合并为一段 RAW（减少 chunk 数）
"""
import os
import sys
import struct

MAGIC = 0xED26FF3A
CHUNK_RAW = 0xCAC1
CHUNK_DONT_CARE = 0xCAC3
HDR_FMT = "<IHHHHIIII"
CHUNK_FMT = "<HHII"


def diff_runs(a_path, b_path, blk, gap):
    size = os.path.getsize(a_path)
    if size != os.path.getsize(b_path):
        raise SystemExit("两个镜像大小不一致")
    total = size // blk
    runs, cur = [], None
    with open(a_path, "rb") as fa, open(b_path, "rb") as fb:
        for i in range(total):
            a = fa.read(blk)
            b = fb.read(blk)
            if a != b:
                if cur is None:
                    cur = [i, i + 1]
                elif i - cur[1] < gap:
                    cur[1] = i + 1
                else:
                    runs.append(tuple(cur))
                    cur = [i, i + 1]
    if cur:
        runs.append(tuple(cur))
    return total, runs


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    a, b, out = sys.argv[1], sys.argv[2], sys.argv[3]
    blk = int(sys.argv[4]) if len(sys.argv) > 4 else 4096
    gap = int(sys.argv[5]) if len(sys.argv) > 5 else 8

    total, runs = diff_runs(a, b, blk, gap)
    changed = sum(e - s for s, e in runs)
    print(f"总块 {total}，差异段 {len(runs)} 段，需写入 {changed} 块 "
          f"({changed * blk / 1048576:.1f} MiB)")

    chunks, pos = [], 0
    for s, e in runs:
        if s > pos:
            chunks.append((CHUNK_DONT_CARE, s - pos))
        chunks.append((CHUNK_RAW, e - s))
        pos = e
    if pos < total:
        chunks.append((CHUNK_DONT_CARE, total - pos))

    with open(b, "rb") as fb, open(out, "wb") as fo:
        fo.write(struct.pack(HDR_FMT, MAGIC, 1, 0, 28, 12, blk,
                             total, len(chunks), 0))
        pos = 0
        for kind, n in chunks:
            fo.write(struct.pack(CHUNK_FMT, kind, 12, n, 0))
            if kind == CHUNK_RAW:
                fb.seek(pos * blk)
                fo.write(fb.read(n * blk))
            pos += n
        if pos < total:
            fo.write(struct.pack(CHUNK_FMT, CHUNK_DONT_CARE, 12, total - pos, 0))

    print(f"写出 {out}：{os.path.getsize(out)} B "
          f"({os.path.getsize(out) / 1048576:.1f} MiB)")
    for s, e in runs[:12]:
        print(f"  差异 块 {s}..{e - 1}  偏移 {s * blk:#x}  长度 {(e - s) * blk}")
    if len(runs) > 12:
        print(f"  … 共 {len(runs)} 段")
    return 0


if __name__ == "__main__":
    sys.exit(main())