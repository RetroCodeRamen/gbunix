#!/usr/bin/env python3
"""Pack x86/rootfs into a TanuX TRD1 read-only ramdisk image.

Format (little-endian), documented in x86/docs/RAMDISK.md:

  Header, 32 bytes:
    0   u32  magic 'TRD1' (0x31445254)
    4   u16  version 1
    6   u16  file_count
    8   u32  dir_offset (32)
    12  u32  image_bytes (unpadded payload size)
    16  u32  flags (0)
    20  u32  reserved
    24  u32  reserved
    28  u32  reserved

  Directory entries, 32 bytes each, immediately after the header:
    0   16   name, NUL-padded, at most 15 characters
    16  u32  offset from the start of the image
    20  u32  length in bytes
    24  u32  CRC32 (IEEE, zlib/binascii)
    28  u32  reserved

The output is padded to a 512-byte sector. image_bytes is the unpadded size
so the kernel can bound the last file. Stage2 uses image_bytes to decide how
many sectors to load.
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import sys
import zlib

MAGIC = 0x31445254  # TRD1
VERSION = 1
HEADER_BYTES = 32
DIRENT_BYTES = 32
NAME_MAX = 15
MAX_FILES = 80
MAX_BYTES = 320 * 1024


def fail(msg: str) -> None:
    raise SystemExit("mkramdisk: " + msg)


def pack_name(name: str) -> bytes:
    raw = name.encode("ascii")
    if not raw or len(raw) > NAME_MAX:
        fail("name must be 1..%d ASCII characters: %r" % (NAME_MAX, name))
    for ch in raw:
        if ch < 33 or ch > 126 or ch in (47, 92):
            fail("unsupported character in name %r" % name)
    return raw + bytes(16 - len(raw))


def collect_files(rootfs: pathlib.Path) -> list[tuple[str, bytes]]:
    if not rootfs.is_dir():
        fail("missing rootfs directory: %s" % rootfs)
    files: list[tuple[str, bytes]] = []
    for path in sorted(rootfs.iterdir(), key=lambda p: p.name):
        if path.name.startswith("."):
            continue
        if not path.is_file():
            fail("rootfs entry is not a regular file: %s" % path.name)
        files.append((path.name, path.read_bytes()))
    if not files:
        fail("rootfs is empty")
    if len(files) > MAX_FILES:
        fail("too many files: %d" % len(files))
    return files


def build_image(files: list[tuple[str, bytes]]) -> bytes:
    dir_bytes = HEADER_BYTES + len(files) * DIRENT_BYTES
    payload = bytearray()
    entries = []
    offset = dir_bytes
    for name, data in files:
        crc = zlib.crc32(data) & 0xFFFFFFFF
        entries.append((pack_name(name), offset, len(data), crc))
        payload.extend(data)
        offset += len(data)

    image_bytes = dir_bytes + len(payload)
    if image_bytes > MAX_BYTES:
        fail("image %d exceeds %d-byte cap" % (image_bytes, MAX_BYTES))

    header = struct.pack(
        "<IHHIIIIII",
        MAGIC,
        VERSION,
        len(files),
        HEADER_BYTES,
        image_bytes,
        0,
        0,
        0,
        0,
    )
    if len(header) != HEADER_BYTES:
        fail("internal header size %d" % len(header))

    directory = bytearray()
    for name, off, length, crc in entries:
        rec = name + struct.pack("<IIII", off, length, crc, 0)
        if len(rec) != DIRENT_BYTES:
            fail("internal directory size %d" % len(rec))
        directory.extend(rec)

    image = bytes(header) + bytes(directory) + bytes(payload)
    if len(image) != image_bytes:
        fail("internal image size mismatch")
    pad = (512 - (len(image) % 512)) % 512
    return image + bytes(pad)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rootfs", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    rootfs = pathlib.Path(args.rootfs)
    out = pathlib.Path(args.out)
    image = build_image(collect_files(rootfs))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(image)
    print("mkramdisk: %d files, %d bytes -> %s" % (
        len(collect_files(rootfs)), len(image), out
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
