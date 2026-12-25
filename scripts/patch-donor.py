#!/usr/bin/env python3
"""Patch prelinked donor bytes inside the boot kernel image.

The donor kexts (IOSurface, IOMobileGraphicsFamily, ...) are shipped in this
kernel.macho under __PLK_TEXT_EXEC, so a workaround for one of their internal
crashes is a byte edit in the image -- no runtime text write (release kernels
cannot flip text pages to writable: pmap_protect always installs AP_RONA for
kernel_pmap).

Input file: one patch per line, "runtime-va:hexbytes" (4, 8 or 12 bytes),
'#' starts a comment, blank lines ignored.
"""
import struct
import sys

SEG = 0x19
SEG64 = 0x19


def load_segments(data):
    magic, cpu, _, _, ncmds = struct.unpack_from('<Iiiii', data, 0)[0:5]
    if magic != 0xFEEDFACF:
        raise SystemExit('not a 64-bit Mach-O')
    segs = []
    p = 32
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', data, p)
        if cmd == SEG64:
            name = data[p + 8:p + 24].decode('latin1').strip('\0')
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', data, p + 24)
            segs.append((name, vmaddr, vmsize, fileoff, filesize))
        p += cmdsize
    return segs


def main():
    if len(sys.argv) < 3:
        raise SystemExit('usage: patch-donor.py <kernel.macho> <patch-list>')
    image_path, list_path = sys.argv[1], sys.argv[2]
    data = bytearray(open(image_path, 'rb').read())
    segs = load_segments(bytes(data))

    applied = 0
    for lineno, raw in enumerate(open(list_path), 1):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        if ':' not in line:
            raise SystemExit('%s:%d: expected VA:hexbytes' % (list_path, lineno))
        va_text, bytes_text = line.split(':', 1)
        va = int(va_text, 0)
        payload = bytes.fromhex(bytes_text.strip())
        for name, vmaddr, vmsize, fileoff, filesize in segs:
            if vmaddr <= va < vmaddr + max(vmsize, filesize) and filesize:
                off = fileoff + (va - vmaddr)
                break
        else:
            raise SystemExit('%s:%d: 0x%x is outside every segment' % (list_path, lineno, va))
        if off + len(payload) > len(data):
            raise SystemExit('%s:%d: patch runs past end of image' % (list_path, lineno))
        old = bytes(data[off:off + len(payload)])
        data[off:off + len(payload)] = payload
        print('PATCH %s +0x%x %s: %s -> %s' % (
            name, va - vmaddr, va_text, old.hex(), payload.hex()))
        applied += 1

    if applied:
        open(image_path, 'wb').write(bytes(data))
    print('patched %d site(s) in %s' % (applied, image_path))


if __name__ == '__main__':
    main()