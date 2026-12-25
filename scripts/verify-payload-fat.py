#!/usr/bin/env python3
"""Independent reader for the payload FAT32 image.

Walks the directory tree the way a UEFI FAT driver would: reads the BPB, walks
the FAT, decodes LFN entries, prints each file with its size and SHA-256, and
compares the bytes against the source files given on the command line.

    python3 verify-payload-fat.py payload.img kernel.macho unixnu.toml adt.dtb
"""
import hashlib
import struct
import sys
from pathlib import Path

SECTOR = 512


def decode_bpb(img: bytes) -> dict:
    bps, spc, reserved, nfats = struct.unpack_from('<HBHB', img, 11)
    media = img[21]
    total16 = struct.unpack_from('<H', img, 19)[0]
    fat16 = struct.unpack_from('<H', img, 22)[0]
    total32 = struct.unpack_from('<I', img, 32)[0]
    fat32 = struct.unpack_from('<I', img, 36)[0]
    return {
        'bytes_per_sector': bps,
        'sectors_per_cluster': spc,
        'reserved': reserved,
        'num_fats': nfats,
        'media': media,
        'total_sectors': total32 or total16,
        'fat_sectors': fat32 or fat16,
        'label': img[71:82].decode('ascii', 'replace').strip(),
    }


def fat_bytes(img: bytes, bpb: dict) -> bytes:
    start = bpb['reserved'] * bpb['bytes_per_sector']
    size = bpb['fat_sectors'] * bpb['bytes_per_sector']
    return img[start:start + size]


def chain(fat: bytes, cluster: int) -> list[int]:
    out = []
    while 2 <= cluster < 0x0FFFFFF8:
        out.append(cluster)
        off = cluster * 4
        cluster = struct.unpack_from('<I', fat, off)[0] & 0x0FFFFFFF
        if len(out) > 400000:
            raise RuntimeError('FAT loop')
    return out


def read_cluster(img: bytes, bpb: dict, cluster: int) -> bytes:
    cs = bpb['sectors_per_cluster'] * bpb['bytes_per_sector']
    start = (bpb['reserved'] + bpb['num_fats'] * bpb['fat_sectors'] +
             (cluster - 2) * bpb['sectors_per_cluster']) * bpb['bytes_per_sector']
    return img[start:start + cs]


def read_file(img: bytes, bpb: dict, fat: bytes, first: int, size: int) -> bytes:
    data = b''.join(read_cluster(img, bpb, c) for c in chain(fat, first))
    return data[:size]


def lfn_name(entries: list[bytes]) -> str | None:
    if not entries:
        return None
    parts = {}
    for e in entries:
        order = e[0] & 0x1F
        parts[order] = e[1:11] + e[14:26] + e[28:32]
    out = bytearray()
    for order in sorted(parts):
        chunk = parts[order]
        for i in range(0, len(chunk), 2):
            unit = chunk[i:i + 2]
            if unit == b'\x00\x00':
                break
            out += unit
    return out.decode('utf-16-le', 'replace')


def walk(img: bytes, bpb: dict, fat: bytes, cluster: int, prefix: str, out: list) -> None:
    data = b''.join(read_cluster(img, bpb, c) for c in chain(fat, cluster))
    pending: list[bytes] = []
    for off in range(0, len(data), 32):
        entry = data[off:off + 32]
        if entry[0] == 0x00:
            break
        if entry[0] == 0xE5:
            pending.clear()
            continue
        attr = entry[11]
        if attr == 0x0F:
            pending.append(entry)
            continue
        if attr & 0x08:
            pending.clear()
            continue
        name = lfn_name(pending)
        short = entry[0:11].decode('ascii', 'replace')
        if name is None:
            base = short[:8].strip()
            ext = short[8:11].strip()
            name = base + ('.' + ext if ext else '')
        pending.clear()
        hi = struct.unpack_from('<H', entry, 20)[0]
        lo = struct.unpack_from('<H', entry, 26)[0]
        first = (hi << 16) | lo
        size = struct.unpack_from('<I', entry, 28)[0]
        if name in ('.', '..'):
            pending.clear()
            continue
        path = f'{prefix}/{name}'
        if attr & 0x10:
            out.append((path, None, first))
            walk(img, bpb, fat, first, path, out)
        else:
            out.append((path, size, first))


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    img = Path(sys.argv[1]).read_bytes()
    bpb = decode_bpb(img)
    print(bpb)
    if bpb['bytes_per_sector'] != SECTOR:
        print('!! unexpected sector size')
    fat = fat_bytes(img, bpb)
    root = 2
    entries: list = []
    walk(img, bpb, fat, root, '', entries)
    by_path = {}
    for path, size, first in entries:
        if size is None:
            print(f'  {path}/')
            continue
        blob = read_file(img, bpb, fat, first, size)
        by_path[path] = blob
        print(f'  {path}  {size} B  sha256 {hashlib.sha256(blob).hexdigest()[:16]}')

    sources = sys.argv[2:]
    expected = {
        '/EFI/UniXNU/unixnu.toml': 'toml',
        '/EFI/UniXNU/Payloads/kernel.macho': 'macho',
        '/EFI/UniXNU/Payloads/kernel.macho.adt': 'adt',
    }
    ok = True
    for src in sources:
        kind = None
        for path, suffix in expected.items():
            if src.lower().endswith({'toml': ('.toml',), 'macho': ('.macho',), 'adt': ('.adt', '.dtb')}[suffix]):
                kind = path
                break
        if kind is None:
            if src.lower().endswith('.kebab') or 'mach.release' in src:
                kind = '/EFI/UniXNU/Payloads/kernel.macho'
        if kind is None or kind not in by_path:
            print(f'!! {src}: no matching volume entry')
            ok = False
            continue
        src_bytes = Path(src).read_bytes()
        same = src_bytes == by_path[kind]
        print(f'  {kind} == {Path(src).name}: {"OK" if same else "MISMATCH"}')
        ok &= same
    print('PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())