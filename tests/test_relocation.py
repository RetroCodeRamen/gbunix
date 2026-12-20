"""V11 M2a: authoritative relocation extraction and the GBX5 format.

Every relocation record comes from the toolchain's own metadata: ASxxxx
object R records for SDCC (proven by reproducing ASlink's HEX output byte for
byte), and the emitters' symbolic fixup lists for the assembly SDK and the
host C-subset compiler. The decisive check is that an image relocated by the
GBX5 reference loader equals the same objects independently linked (or
re-emitted) at that base, at aligned, unaligned, odd and bank-end offsets.

Run: python -m tests.test_relocation [/path/to/sdcc]
Without SDCC the compiler-backed cases are SKIP (never PASS).
"""
from pathlib import Path
import shutil, struct, sys, unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'c_sdk'))
from c_sdk import gbx, rellink, sdcc_build, app_sdk
from c_sdk.build_sdcc_apps import SDCC_APPS, LEADERS, build_one, build_group

ROOT = Path(__file__).resolve().parents[1]
COMPILER = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
HAVE_SDCC = bool(shutil.which(COMPILER))
PROBE = ROOT / 'tests' / 'native' / 'relocprobe.c'
RESULTS = {}


def offsets(mem_len):
    room = gbx.BANK - mem_len
    return sorted({min(d, room) for d in (0x001, 0x010, 0x033, 0x0ff, 0x100, 0x2a7, 0x800, room)})


def check_independent(test, info, tag):
    """Relocated GBX5 == independent ASlink link at each offset."""
    data = info['linked'].gbx()
    img = gbx.parse(data)
    done = []
    for d in offsets(img.mem_len):
        ref = info['image_at'](gbx.BASE + d, 'at%x' % d)
        test.assertEqual(gbx.load(data, gbx.BASE + d), ref.memory, '%s at +%#x' % (tag, d))
        # The independent link's own relocation set is the shifted one.
        test.assertEqual(sorted(ref.relocs), sorted(a + d for a in info['linked'].relocs), tag)
        done.append(d)
    return img, done


@unittest.skipUnless(HAVE_SDCC, 'SDCC not available')
class SDCCProbe(unittest.TestCase):
    def test_probe_forms(self):
        """Pointers, tables, half-address bytes, BSS, initialized data, constants."""
        seen = {}

        def inspect(info):
            img, done = check_independent(self, info, 'relocprobe')
            mods = info['modules']()
            res = rellink.link(mods, info['map'], info['ihx'])
            sym = {n: v for n, (v, r) in res.symbols.items()}
            kinds = {k: sum(1 for r in img.relocs if r[1] == k) for k in (gbx.W, gbx.LO, gbx.HI)}
            # Each address form is present: words, and both byte halves.
            self.assertGreater(kinds[gbx.W], 20)
            self.assertGreater(kinds[gbx.LO], 0)
            self.assertGreater(kinds[gbx.HI], 0)
            sites = {o for o, _, _ in img.relocs}
            mem = gbx.load(gbx.pack(img.payload, img.mem_len, img.relocs), gbx.BASE)
            far = gbx.load(info['linked'].gbx(), gbx.BASE + 0x2a7)
            # The const 0xd123 and the kernel pointer 0xc681 are data, not addresses.
            for name, value in (('_looks_like_address', 0xd123), ('_kernel_byte', 0xc681)):
                off = sym[name] - gbx.BASE
                self.assertEqual(struct.unpack_from('<H', mem, off)[0], value)
                self.assertEqual(struct.unpack_from('<H', far, off)[0], value)
                self.assertNotIn(off, sites)
            # Every 0xd123 word (the const and the LD HL,#0xd123 argument) is unchanged.
            hits = [i for i in range(len(mem) - 1) if mem[i:i + 2] == b'\x23\xd1']
            self.assertGreaterEqual(len(hits), 2)
            for i in hits:
                self.assertEqual(far[i:i + 2], b'\x23\xd1')
                self.assertNotIn(i, sites)
            # Syscall gates and kernel WRAM are absolute: no record targets them.
            self.assertTrue(all(gbx.BASE <= t <= gbx.BASE + img.mem_len for _, _, t in img.relocs))
            # Initialized pointer data (init_ptrs, hook) relocates, incl. one-past-end.
            ptrs = sym['_init_ptrs'] - gbx.BASE
            buf = sym['_bss_buf']
            for k, want in enumerate((buf, buf + 5, buf + 24)):
                self.assertIn(ptrs + 2 * k, sites)
                self.assertEqual(struct.unpack_from('<H', far, ptrs + 2 * k)[0], want + 0x2a7)
            self.assertIn(sym['_hook'] - gbx.BASE, sites)
            # BSS is memory, not payload.
            self.assertLess(sym['_bss_buf'] - gbx.BASE, img.mem_len)
            seen.update(kinds=kinds, offsets=done, mem=img.mem_len, payload=len(img.payload),
                        relocs=len(img.relocs))
        sdcc_build.build(PROBE, COMPILER, inspect=inspect)
        RESULTS['relocprobe'] = seen
        self.assertTrue(seen)


@unittest.skipUnless(HAVE_SDCC, 'SDCC not available')
class SDCCCatalog(unittest.TestCase):
    def test_every_sdcc_factory_image(self):
        """Every SDCC factory program relocates exactly like an independent link."""
        for src, dst, argv in SDCC_APPS:
            with self.subTest(app=dst):
                got = {}

                def inspect(info):
                    img, done = check_independent(self, info, dst)
                    got.update(offsets=done, relocs=len(img.relocs), mem=img.mem_len,
                               payload=len(img.payload),
                               lo=sum(1 for r in img.relocs if r[1] == gbx.LO),
                               hi=sum(1 for r in img.relocs if r[1] == gbx.HI))
                data = build_one(src, dst, argv, COMPILER, inspect=inspect)
                img = gbx.parse(data)
                self.assertTrue(img.reloc)
                self.assertEqual(img.kind, 3 if dst in LEADERS else 1)
                got['gbx_bytes'] = len(data)
                RESULTS[dst] = got

    def test_group_is_fixed(self):
        data = build_group('sdcc/proc_root.c', 'sdcc/proc_peer.c', COMPILER)
        img = gbx.parse(data)
        self.assertEqual((img.kind, img.extra_banks, img.reloc), (2, 1, False))
        with self.assertRaises(gbx.GBXError):
            gbx.load(data, gbx.BASE + 0x100)


class Emitters(unittest.TestCase):
    """Assembly SDK and C-subset images: relocated == re-emitted at that base."""

    def emit_at(self, base, fn):
        """Re-run an emitter with its link base at ``base``; raw bytes out."""
        old, finish = app_sdk.BASE, app_sdk.App.finish
        app_sdk.BASE = base
        app_sdk.App.finish = lambda self, *a, **k: bytes(self.raw())
        try:
            return fn()
        finally:
            app_sdk.BASE, app_sdk.App.finish = old, finish

    def test_asm_examples(self):
        for name, data in app_sdk.examples().items():
            img = gbx.parse(data)
            self.assertTrue(img.reloc, name)
            for d in offsets(img.mem_len):
                other = self.emit_at(gbx.BASE + d, app_sdk.examples)[name]
                self.assertEqual(gbx.load(data, gbx.BASE + d), other.ljust(img.mem_len, b'\0'), name)

    def test_cc_subset(self):
        from c_sdk.cc import compile_file
        for name in ('basename', 'cfile', 'chello', 'cblock', 'true', 'uniq', 'fmtdemo'):
            src = next(p for p in (ROOT / 'c_sdk' / 'examples' / (name + '.c'), ROOT / 'c_sdk' / 'ports' / (name + '.c')) if p.exists())
            data = compile_file(src)
            img = gbx.parse(data)
            self.assertTrue(img.reloc, name)
            for d in offsets(img.mem_len):
                other = self.emit_at(gbx.BASE + d, lambda: compile_file(src))
                self.assertEqual(gbx.load(data, gbx.BASE + d), other.ljust(img.mem_len, b'\0'), (name, d))
            RESULTS['cc:' + name] = dict(relocs=len(img.relocs), mem=img.mem_len, payload=len(img.payload))

    def test_banked_images_are_fixed(self):
        from c_sdk.banked_sdk import demo
        img = gbx.parse(demo())
        self.assertEqual((img.extra_banks, img.reloc), (2, False))


class Malformed(unittest.TestCase):
    """The validator fails closed on every malformed image."""

    def good(self):
        a = app_sdk.App()
        a.address(0x21, 'msg'); a.address(0xcd, app_sdk.PUTS); a.emit(0xaf, 0xc9); a.text('msg', 'hi')
        return a.finish()

    def test_good_roundtrip(self):
        data = self.good()
        img = gbx.parse(data)
        self.assertEqual(img.relocs, [(1, gbx.W, 0xd008)])  # LD HL,msg; CALL; XOR; RET; msg
        self.assertEqual(gbx.load(data, 0xd100)[1:3], b'\x08\xd1')

    def mutate(self, data, at, value):
        b = bytearray(data)
        b[at] = value
        return bytes(b)

    def test_rejections(self):
        data = self.good()
        plen = len(gbx.parse(data).payload)
        rel = 16 + plen
        bad = {
            'magic': b'GBX\x04' + data[4:],
            'truncated header': data[:12],
            'truncated payload': data[:16 + plen - 1],
            'truncated relocation': data[:-1],
            'trailing byte': data + b'\0',
            'reserved flags': self.mutate(data, 7, data[7] | 0x04),
            'reserved word': self.mutate(data, 14, 1),
            'memory below payload': data[:8] + struct.pack('<H', plen - 1) + data[10:],
            'memory beyond bank': data[:8] + struct.pack('<H', 4097) + data[10:],
            'entry outside': data[:10] + struct.pack('<H', plen) + data[12:],
            'kind 3 record': data[:rel] + struct.pack('<H', 1 | 3 << 14),
            'site past payload': data[:rel] + struct.pack('<H', plen - 1),
            'target outside image': data[:16 + 1] + b'\x00\xe0' + data[16 + 3:],
            'relocations on fixed image': self.mutate(data, 7, 0),
            'count too large': data[:12] + struct.pack('<H', 2) + data[14:],
            'extra banks mismatch': self.mutate(data, 6, 1),
        }
        # Duplicate / overlapping / descending sites.
        two = gbx.pack(bytes([0x21, 0x00, 0xd0, 0x21, 0x00, 0xd0]), 6, [(1, gbx.W, 0xd000), (4, gbx.W, 0xd000)])
        hdr, body = two[:16 + 6], two[16 + 6:]
        bad['duplicate'] = hdr[:12] + struct.pack('<H', 2) + hdr[14:] + body[:2] + body[:2]
        bad['overlap'] = hdr + body[:2] + struct.pack('<H', 2)
        bad['descending'] = hdr + body[2:] + body[:2]
        lo = gbx.pack(bytes([0x3e, 0x02, 0xc9]), 3, [(1, gbx.LO, 0xd002)])
        bad['lo target outside'] = lo[:-1] + b'\xe1'
        for name, blob in bad.items():
            with self.subTest(case=name):
                with self.assertRaises(gbx.GBXError):
                    gbx.parse(blob)
        RESULTS['malformed_rejected'] = sorted(bad)

    def test_relocatable_flags(self):
        with self.assertRaises(gbx.GBXError):
            gbx.pack(bytes(5000), 4096, [], extra_banks=1, reloc=True)
        with self.assertRaises(gbx.GBXError):
            gbx.load(app_sdk.pack(b'\xc9'), 0xd010)
        with self.assertRaises(gbx.GBXError):
            gbx.load(self.good(), 0xe000 - 2)


class ObjectFormat(unittest.TestCase):
    """rellink refuses objects and links it cannot reproduce exactly."""
    MAP = """Area                                    Addr        Size        Decimal Bytes (Attributes)
--------------------------------        ----        ----        ------- ----- ------------
_CODE                               0000D000    00000006 =           6. bytes (REL,CON)

         Value  Global                             Global Defined In Module
         -----  --------------------------------   ------------------------
     0000D000  _main                              m

Files Linked                              [ module(s) ]

m.rel                                     [ m ]


"""
    REL = """XL4
H 1 areas 1 global symbols
M m
S .__.ABS. Def00000000
A _CODE size 6 flags 0 addr 0
S _main Def00000000
T 00 00 00 00 21 03 00 C3 00 30
R 00 00 00 00 00 05 00 00
"""
    @staticmethod
    def ihx(data, addr=0xd000):
        rec = bytes([len(data), addr >> 8, addr & 255, 0]) + data
        return ':%s%02X\n:00000001FF\n' % (rec.hex().upper(), -sum(rec) & 255)
    IHX = ihx.__func__(bytes.fromhex('2103D0C30030'))

    def test_reproduces(self):
        res = rellink.link({'m': rellink.parse_rel(self.REL)}, self.MAP, self.IHX)
        self.assertEqual(res.relocs, {0xd001: (gbx.W, 0xd003)})   # JP 3000 is absolute

    def test_failures(self):
        cases = {
            'ihx differs': (self.REL, self.ihx(bytes.fromhex('2103D0C30031'))),
            'ihx missing byte': (self.REL, self.ihx(bytes.fromhex('2103D0C300'))),
            'unknown mode': (self.REL.replace('R 00 00 00 00 00 05', 'R 00 00 00 00 F0 05'), self.IHX),
            'R without T': (self.REL.replace('T 00 00 00 00 21 03 00 C3 00 30\n', ''), self.IHX),
            'area index': (self.REL.replace('R 00 00 00 00 00 05 00 00', 'R 00 00 00 00 00 05 07 00'), self.IHX),
            'offset in address': (self.REL.replace('00 05 00 00', '00 02 00 00'), self.IHX),
            'field past record': (self.REL.replace('00 05 00 00', '00 09 00 00'), self.IHX),
            'undefined symbol': (self.REL.replace('00 05 00 00', '02 05 05 00'), self.IHX),
            'nonempty abs area': (self.REL.replace('A _CODE size 6 flags 0', 'A _CODE size 6 flags 8'), self.IHX),
            'no header': (self.REL[4:], self.IHX),
            'bad hex': (self.REL.replace('21 03', '21 0G'), self.IHX),
        }
        for name, (rel, ihx) in cases.items():
            with self.subTest(case=name):
                with self.assertRaises(rellink.RelError):
                    rellink.link({'m': rellink.parse_rel(rel)}, self.MAP, ihx)
        with self.assertRaises(rellink.RelError):
            rellink.link({}, self.MAP, self.IHX)  # linked module not supplied


if __name__ == '__main__':
    import json
    print('SDCC:', 'available' if HAVE_SDCC else 'SKIP (compiler-backed cases not validated)')
    out = unittest.main(argv=[sys.argv[0], '-v'], exit=False)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(RESULTS, indent=1, sort_keys=True) + '\n')
    sys.exit(not out.result.wasSuccessful())
