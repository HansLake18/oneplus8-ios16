#!/usr/bin/env python3
"""Stream-convert a raw disk image into an AOSP sparse image.

Same on-disk format as `mk_sparse.py`, but scans/writes chunk by chunk
(4 MiB at a time) instead of holding the whole image in memory.

Usage: mk_sparse_stream.py <raw.img> <out.simg> [block_size] [max_chunk_blocks]
"""
import os
import struct
import sys

MAGIC = 0xED26FF3A
CHUNK_RAW = 0xCAC1
CHUNK_FILL = 0xCAC2


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    src, dst = sys.argv[1], sys.argv[2]
    blk = int(sys.argv[3]) if len(sys.argv) > 3 else 4096
    max_blocks = int(sys.argv[4]) if len(sys.argv) > 4 else 1024

    size = os.path.getsize(src)
    if size % blk:
        print("size not a multiple of block size", file=sys.stderr)
        return 1
    total_blocks = size // blk
    batch_blocks = max_blocks
    batch_bytes = batch_blocks * blk
    zeros = b"\0" * batch_bytes

    with open(src, "rb") as f, open(dst, "wb") as out:
        out.write(b"\0" * 28)  # patched with final header below
        chunks = 0
        block_index = 0
        while block_index < total_blocks:
            want = min(batch_blocks, total_blocks - block_index)
            nbytes = want * blk
            data = f.read(nbytes)
            if len(data) < nbytes:
                data += b"\0" * (nbytes - len(data))
            is_zero = (data == zeros if nbytes == len(zeros) else data == b"\0" * nbytes)
            if is_zero:
                out.write(struct.pack("<HHII", CHUNK_FILL, 0, want, 12 + 4))
                out.write(struct.pack("<I", 0))
            else:
                out.write(struct.pack("<HHII", CHUNK_RAW, 0, want, 12 + nbytes))
                out.write(data)
            chunks += 1
            block_index += want
        out.seek(0)
        out.write(struct.pack(
            "<IHHHHIIII",
            MAGIC, 1, 0, 28, 12, blk,
            total_blocks, chunks, 0,
        ))
    print("raw=%d blocks=%d chunks=%d out=%d bytes"
          % (size, total_blocks, chunks, os.path.getsize(dst)))
    return 0


if __name__ == "__main__":
    sys.exit(main())