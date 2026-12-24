#!/usr/bin/env python3
"""Pack a linked i386 ELF payload into the TanuX GBX-i386 container.

Header, 20 bytes, little-endian. See x86/docs/ABI-X86.md.

  0  3  magic GBX
  3  1  ABI byte 1
  4  1  architecture 0x86 (i386); 0x53 is SM83
  5  1  reserved 0
  6  2  reserved 0
  8  4  payload length
 12  4  BSS size
 16  4  entry offset
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import sys

MAGIC = b"GBX"
ABI = 1
ARCH_I386 = 0x86
ARCH_SM83 = 0x53
HDR = 20
IMAGE_MAX = 65536


def fail(msg: str) -> None:
    raise SystemExit("packgbx: " + msg)


def elf_bss_and_entry(elf: bytes, payload_len: int) -> tuple[int, int]:
    if len(elf) < 52 or elf[0:4] != b"\x7fELF" or elf[4] != 1 or elf[5] != 1:
        fail("not a little-endian ELF32 image")
    e_entry = struct.unpack_from("<I", elf, 24)[0]
    e_phoff = struct.unpack_from("<I", elf, 28)[0]
    e_phentsize = struct.unpack_from("<H", elf, 42)[0]
    e_phnum = struct.unpack_from("<H", elf, 44)[0]
    min_vaddr = None
    max_filesz = 0
    max_memsz = 0
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, _p_off, p_vaddr, _p_paddr, p_filesz, p_memsz, _fl, _al = struct.unpack_from(
            "<IIIIIIII", elf, off
        )
        if p_type != 1:
            continue
        if min_vaddr is None or p_vaddr < min_vaddr:
            min_vaddr = p_vaddr
        end_file = p_vaddr + p_filesz
        end_mem = p_vaddr + p_memsz
        if end_file > max_filesz:
            max_filesz = end_file
        if end_mem > max_memsz:
            max_memsz = end_mem
    if min_vaddr is None:
        fail("ELF has no PT_LOAD segment")
    file_span = max_filesz - min_vaddr
    mem_span = max_memsz - min_vaddr
    if payload_len > file_span:
        fail("binary payload larger than ELF file span")
    bss = mem_span - payload_len
    if bss < 0:
        bss = 0
    entry = e_entry - min_vaddr
    if entry < 0 or entry >= payload_len:
        fail("entry is outside the payload")
    return bss, entry


def pack_image(payload: bytes, bss: int, entry: int) -> bytes:
    if not payload:
        fail("empty payload")
    if len(payload) + bss > IMAGE_MAX:
        fail("payload+BSS exceeds 64 KiB")
    header = MAGIC + bytes([ABI, ARCH_I386, 0]) + struct.pack("<HIII", 0, len(payload), bss, entry)
    if len(header) != HDR:
        fail("internal header size")
    return header + payload


def fixture(kind: str) -> bytes:
    if kind == "badhdr":
        return b"NOTGBX-BAD-HEADER"
    if kind == "sm83gbx":
        # Plausible SM83 GBX5 prefix: magic GBX, ABI 05, then dummy bytes.
        return b"GBX" + bytes([5, 16, 0, 0, 0, 16, 0, 0, 0, 0, 0, 0, 0])
    if kind == "badarch":
        payload = b"\xf4"
        header = MAGIC + bytes([ABI, ARCH_SM83, 0]) + struct.pack(
            "<HIII", 0, len(payload), 0, 0
        )
        return header + payload
    if kind == "toobig":
        payload_len = IMAGE_MAX + 1
        header = MAGIC + bytes([ABI, ARCH_I386, 0]) + struct.pack(
            "<HIII", 0, payload_len, 0, 0
        )
        return header + bytes(payload_len)
    fail("unknown fixture %r" % kind)
    return b""


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf")
    parser.add_argument("--bin")
    parser.add_argument("--fixture")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.fixture:
        out.write_bytes(fixture(args.fixture))
        return 0
    if not args.elf or not args.bin:
        fail("need --elf and --bin, or --fixture")
    elf = pathlib.Path(args.elf).read_bytes()
    payload = pathlib.Path(args.bin).read_bytes()
    bss, entry = elf_bss_and_entry(elf, len(payload))
    out.write_bytes(pack_image(payload, bss, entry))
    print("packgbx: %s payload=%d bss=%d entry=%d" % (out, len(payload), bss, entry))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
