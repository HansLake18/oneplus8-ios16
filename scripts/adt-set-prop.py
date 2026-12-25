#!/usr/bin/env python3
"""Set (add or replace) one property of arbitrary length on a node of an Apple
device tree (ADT), so /chosen can carry properties the kernel reads before any
driver runs - /chosen/root-matching above all.

    node := u32 prop_count; u32 child_count; prop[prop_count]; node[child_count]
    prop := char name[32]; u32 length; u8 value[length]; pad to 4

The whole tree is re-serialised, so every other node keeps its bytes and order.

    adt-set-prop.py <in.dtb> <out.dtb> <node-path> <prop> <value>
    adt-set-prop.py in.dtb out.dtb chosen root-matching --file root-matching.xml
    adt-set-prop.py in.dtb out.dtb chosen root-matching --hex 3c64696374...
    adt-set-prop.py in.dtb out.dtb chosen --list
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

NAME_PAD = 32
HEADER = 8
ALIGN = 4


class Node:
    def __init__(self) -> None:
        self.props: list[tuple[bytes, bytes]] = []
        self.children: list['Node'] = []

    @property
    def name(self) -> str:
        for raw, value in self.props:
            if raw.split(b'\x00', 1)[0] == b'name':
                return value.split(b'\x00', 1)[0].decode('latin1')
        return ''


def parse(data: bytes, offset: int) -> tuple[Node, int]:
    props, children = struct.unpack_from('<II', data, offset)
    node = Node()
    offset += HEADER
    for _ in range(props):
        raw = data[offset:offset + NAME_PAD]
        length = struct.unpack_from('<I', data, offset + NAME_PAD)[0]
        offset += NAME_PAD + 4
        node.props.append((raw, data[offset:offset + length]))
        offset += (length + ALIGN - 1) // ALIGN * ALIGN
    for _ in range(children):
        child, offset = parse(data, offset)
        node.children.append(child)
    return node, offset


def serialize(node: Node, out: bytearray) -> None:
    out += struct.pack('<II', len(node.props), len(node.children))
    for raw, value in node.props:
        name = raw[:NAME_PAD].ljust(NAME_PAD, b'\x00')
        out += name
        out += struct.pack('<I', len(value))
        out += value
        out += b'\x00' * ((ALIGN - len(value) % ALIGN) % ALIGN)
    for child in node.children:
        serialize(child, out)


def find(node: Node, path: str) -> Node | None:
    if not path:
        return node
    head, _, tail = path.partition('/')
    for child in node.children:
        if child.name == head:
            return find(child, tail)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('input')
    ap.add_argument('output', nargs='?')
    ap.add_argument('path', nargs='?', default='')
    ap.add_argument('prop', nargs='?')
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--file')
    group.add_argument('--hex')
    group.add_argument('--string')
    group.add_argument('--list', action='store_true')
    ap.add_argument('--nul', action='store_true', help='append a NUL to the value')
    args = ap.parse_args()

    data = Path(args.input).read_bytes()
    root, consumed = parse(data, 0)
    if consumed > len(data):
        print(f'{args.input}: parse overran the file', file=sys.stderr)
        return 1

    node = find(root, args.path or '')
    if node is None:
        print(f'{args.input}: no node /{args.path}', file=sys.stderr)
        return 1

    if args.list:
        for raw, value in node.props:
            name = raw.split(b'\x00', 1)[0].decode('latin1')
            print(f'/{args.path}:{name} len={len(value)} {value[:32]!r}')
        return 0

    if not args.prop:
        print('a property name or --list is required', file=sys.stderr)
        return 1
    if args.file:
        value = Path(args.file).read_bytes()
    elif args.hex:
        value = bytes.fromhex(args.hex)
    elif args.string:
        value = args.string.encode()
    else:
        print('one of --file/--hex/--string is required', file=sys.stderr)
        return 1
    if args.nul:
        value += b'\x00'

    key = args.prop.encode().ljust(NAME_PAD, b'\x00')[:NAME_PAD]
    replaced = False
    for index, (raw, _) in enumerate(node.props):
        if raw[:NAME_PAD] == key:
            node.props[index] = (raw, value)
            replaced = True
            break
    if not replaced:
        node.props.append((key, value))

    out = bytearray()
    serialize(root, out)
    if args.output:
        Path(args.output).write_bytes(out)
        print(f'/{args.path}:{args.prop} len={len(value)} -> {args.output} ({len(data)} -> {len(out)} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())