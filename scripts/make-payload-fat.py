#!/usr/bin/env python3
"""Build the UniXNU boot payload: a FAT32 volume holding

    /EFI/UniXNU/unixnu.toml
    /EFI/UniXNU/Payloads/kernel.macho
    /EFI/UniXNU/Payloads/kernel.macho.adt

Everything is written byte by byte into a regular file. No disk formatter, no
block device, no mount: only the output path is touched.

Geometry: 512-byte sectors, 32 reserved sectors, 2 FATs, 1 sector per cluster,
FAT32, superfloppy (VBR at offset 0). Long names use LFN entries; timestamps
are pinned to 1980-01-01 so the image is reproducible for the same inputs.
"""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

SECTOR = 512
RESERVED = 32
NUM_FATS = 2
SPC = 1
TOTAL_SECTORS = 131072          # 64 MiB, matches [payload] size_mib = 64
DATE_1980 = (1 << 5) | 1        # year 0, month 1, day 1
TIME_0 = 0


# ---------------------------------------------------------------- short names
def short_name(name: str, used: set[str]) -> bytes:
    """Return the 11-byte 8.3 form for `name` (upper case, space padding)."""
    base, _, ext = name.partition('.')
    base = base.upper()
    ext = ext.upper()[:3]
    legal = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-~')
    if len(base) <= 8 and all(c in legal for c in base) and all(c.isalnum() for c in ext):
        candidate = f'{base:<8}{ext:<3}'
        if candidate not in used:
            used.add(candidate)
            return candidate.encode()
    stem = ''.join(c for c in base if c.isalnum())[:6] or 'FILE'
    for n in range(1, 1000):
        candidate = f'{stem}~{n}'.ljust(8) + f'{ext:<3}'
        if candidate not in used:
            used.add(candidate)
            return candidate.encode()
    raise RuntimeError(f'no short name left for {name}')


def lfn_checksum(short11: bytes) -> int:
    s = 0
    for byte in short11:
        s = ((0x80 if (s & 1) else 0) + (s >> 1) + byte) & 0xFF
    return s


def lfn_entries(name: str, short11: bytes) -> list[bytes]:
    """LFN directory entries for `name`, in on-disk order (last chunk first)."""
    qname = name.encode('utf-16-le')
    chunks = [qname[i:i + 26] for i in range(0, len(qname), 26)]
    checksum = lfn_checksum(short11)
    entries = []
    for index, chunk in enumerate(reversed(chunks)):
        order = len(chunks) - index
        if index == 0:
            order |= 0x40
        payload = chunk + b'\x00\x00' * (13 - len(chunk) // 2)
        entries.append(struct.pack('<B10sBBB12sH4s',
                                   order,
                                   payload[0:10],
                                   0x0F,
                                   0,
                                   checksum,
                                   payload[10:22],
                                   0,
                                   payload[22:26]))
    return entries



def dot_entry(name11: bytes, cluster: int) -> bytes:
    """A "." or ".." directory entry (attr DIRECTORY, 8.3 name, no LFN)."""
    return struct.pack('<11sBBBHHHHHHHI',
                       name11, 0x10, 0, 0,
                       TIME_0, DATE_1980, DATE_1980,
                       cluster >> 16,
                       TIME_0, DATE_1980,
                       cluster & 0xFFFF, 0)


def dirent(name: str, attr: int, cluster: int, size: int,
           used: set[str]) -> list[bytes]:
    short11 = short_name(name, used)
    entries = lfn_entries(name, short11)
    entries.append(struct.pack('<11sBBBHHHHHHHI',
                               short11, attr, 0, 0,
                               TIME_0, DATE_1980, DATE_1980,
                               cluster >> 16,
                               TIME_0, DATE_1980,
                               cluster & 0xFFFF, size))
    return entries


# -------------------------------------------------------------------- builder
class Fat32Builder:
    def __init__(self) -> None:
        fat_bytes = 1
        while True:
            data_start = RESERVED + NUM_FATS * fat_bytes
            clusters = TOTAL_SECTORS - data_start
            if fat_bytes * SECTOR // 4 >= clusters + 2:
                break
            fat_bytes += 1
        self.fat_sectors = fat_bytes
        self.data_start = RESERVED + NUM_FATS * fat_bytes
        self.n_clusters = TOTAL_SECTORS - self.data_start
        self.fat = bytearray(fat_bytes * SECTOR)
        self.set_fat(0, 0x0FFFFFF8)
        self.set_fat(1, 0x0FFFFFFF)
        self.next_cluster = 2

    def set_fat(self, cluster: int, value: int) -> None:
        self.fat[cluster * 4:cluster * 4 + 4] = struct.pack('<I', value)

    def alloc(self, count: int) -> int:
        first = self.next_cluster
        for c in range(first, first + count):
            self.set_fat(c, 0x0FFFFFFF if c == first + count - 1 else c + 1)
        self.next_cluster = first + count
        return first

    def layout(self) -> dict[str, int]:
        # root(2) holds EFI; EFI holds UniXNU; UniXNU holds unixnu.toml and
        # Payloads; Payloads holds the kernel files.
        return {
            'root': self.alloc(1),
            'EFI': self.alloc(1),
            'UniXNU': self.alloc(1),
            'Payloads': self.alloc(1),
        }

    def dir_blob(self, entries: list[bytes]) -> bytes:
        blob = bytearray(SECTOR)
        offset = 0
        for entry in entries:
            blob[offset:offset + 32] = entry
            offset += 32
        if offset > SECTOR:
            raise RuntimeError('directory does not fit in one cluster')
        return bytes(blob)


def build(out: Path, files: dict[str, Path], label: str = 'KEBABESP') -> None:
    b = Fat32Builder()
    dirs = b.layout()

    data: dict[str, int] = {}
    for path_in_volume, host in files.items():
        sectors = max(1, (host.stat().st_size + SECTOR - 1) // SECTOR)
        data[path_in_volume] = b.alloc(sectors)

    used: set[str] = set()
    root_entries = dirent('EFI', 0x10, dirs['EFI'], 0, used)
    efi_entries = ([dot_entry(b'.          ', dirs['EFI']),
                    dot_entry(b'..         ', dirs['root'])] +
                   dirent('UniXNU', 0x10, dirs['UniXNU'], 0, used))
    unixnu_entries = ([dot_entry(b'.          ', dirs['UniXNU']),
                       dot_entry(b'..         ', dirs['EFI'])] +
                      dirent('unixnu.toml', 0x20,
                             data['EFI/UniXNU/unixnu.toml'],
                             files['EFI/UniXNU/unixnu.toml'].stat().st_size, used) +
                      dirent('Payloads', 0x10, dirs['Payloads'], 0, used))
    payload_entries = [dot_entry(b'.          ', dirs['Payloads']),
                       dot_entry(b'..         ', dirs['UniXNU'])]
    for path_in_volume, host in files.items():
        if not path_in_volume.startswith('EFI/UniXNU/Payloads/'):
            continue
        base = path_in_volume.rsplit('/', 1)[1]
        payload_entries += dirent(base, 0x20, data[path_in_volume],
                                  host.stat().st_size, used)

    img = bytearray(TOTAL_SECTORS * SECTOR)

    vbr = bytearray(SECTOR)
    vbr[0:3] = b'\xEB\x58\x90'
    vbr[3:11] = b'MSWIN4.1'
    struct.pack_into('<HBHBHHBHHHII', vbr, 11,
                     SECTOR, SPC, RESERVED, NUM_FATS, 0, 0, 0xF8,
                     0, 1, 0, 0, TOTAL_SECTORS)
    struct.pack_into('<IHHIHH', vbr, 36, b.fat_sectors, 0, 0, 2, 1, 6)
    struct.pack_into('<BB', vbr, 64, 0x80, 0)
    vbr[66] = 0x29                                  # extended boot signature
    vbr[67:71] = struct.pack('<I', 0x12345678)      # volume id
    vbr[71:82] = b'KEBABESP   '                     # volume label (11 bytes)
    vbr[82:90] = b'FAT32   '
    vbr[90:94] = struct.pack('<I', b.data_start)
    vbr[94:98] = struct.pack('<I', 0x12345678)
    vbr[510:512] = b'\x55\xAA'
    img[0:SECTOR] = vbr

    for index in range(NUM_FATS):
        offset = (RESERVED + index * b.fat_sectors) * SECTOR
        img[offset:offset + len(b.fat)] = b.fat

    def put(cluster: int, blob: bytes) -> None:
        offset = (b.data_start + cluster - 2) * SECTOR
        img[offset:offset + len(blob)] = blob

    put(dirs['root'], b.dir_blob(root_entries))
    put(dirs['EFI'], b.dir_blob(efi_entries))
    put(dirs['UniXNU'], b.dir_blob(unixnu_entries))
    put(dirs['Payloads'], b.dir_blob(payload_entries))

    for path_in_volume, host in files.items():
        offset = (b.data_start + data[path_in_volume] - 2) * SECTOR
        blob = host.read_bytes()
        img[offset:offset + len(blob)] = blob

    if len(img) != TOTAL_SECTORS * SECTOR:
        raise RuntimeError(f'image length drifted to {len(img)}')
    out.write_bytes(img)
    print(f'{out}: {len(img)} bytes, {b.n_clusters} clusters, '
          f'FAT {b.fat_sectors} sectors each, data at sector {b.data_start}')
    for name, host in files.items():
        print(f'  /{name}  {host.stat().st_size} B @ cluster {data[name]}')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--toml', type=Path, required=True)
    ap.add_argument('--kernel', type=Path, required=True)
    ap.add_argument('--adt', type=Path)
    args = ap.parse_args()
    files = {
        'EFI/UniXNU/unixnu.toml': args.toml,
        'EFI/UniXNU/Payloads/kernel.macho': args.kernel,
    }
    if args.adt:
        files['EFI/UniXNU/Payloads/kernel.macho.adt'] = args.adt
    build(args.out, files)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
