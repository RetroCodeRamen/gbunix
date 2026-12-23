"""V11 M0 footprint inventory: parsers, malformed linker maps, relocation
classification, footprint arithmetic, extent simulation and catalog coverage.

Run: python -m tests.test_memory_inventory [/path/to/sdcc]
Without a usable SDCC only the offline tests run, and the compiler-backed
cases are reported as SKIP (never as PASS).
"""
from pathlib import Path
import hashlib, json, shutil, sys, unittest
from tools import memory_inventory as mi

ROOT = Path(__file__).resolve().parents[1]
COMPILER = sys.argv[1] if len(sys.argv) > 1 else 'sdcc'
HAVE_SDCC = bool(shutil.which(COMPILER))

# Shape copied from a real SDLD V05.50.4 map (fileview, 0.7.4).
GOOD_MAP = """ASxxxx Linker V05.50.4-SDLD,  page 1.
Hexadecimal  [32-Bits]

Area                                    Addr        Size        Decimal Bytes (Attributes)
--------------------------------        ----        ----        ------- ----- ------------
.  .ABS.                            00000000    00000000 =           0. bytes (ABS,CON)

         Value  Global                             Global Defined In Module
         -----  --------------------------------   ------------------------
     00000000  l__INITIALIZER
     00000000  l__INITIALIZED
     00000113  l__DATA
     000008DC  l__CODE
     0000D040  s__CODE
     0000D920  s__DATA
     0000DA33  s__INITIALIZED
ASxxxx Linker V05.50.4-SDLD,  page 2.
Hexadecimal  [32-Bits]

Area                                    Addr        Size        Decimal Bytes (Attributes)
--------------------------------        ----        ----        ------- ----- ------------
_CODE                               0000D040    000008DC =        2268. bytes (REL,CON)

         Value  Global                             Global Defined In Module
         -----  --------------------------------   ------------------------
     0000D4CC  _main                              fileview

ASxxxx Linker V05.50.4-SDLD,  page 3.
Hexadecimal  [32-Bits]

Area                                    Addr        Size        Decimal Bytes (Attributes)
--------------------------------        ----        ----        ------- ----- ------------
_DATA                               0000D920    00000113 =         275. bytes (REL,CON)

ASxxxx Linker V05.50.4-SDLD,  page 4.

Files Linked                              [ module(s) ]

app.rel                                   [ fileview ]


Libraries Linked                          [ object file ]

gb.lib                                    [ strcpy.rel ]
gb.lib                                    [ ui_session.rel ]

ASxxxx Linker V05.50.4-SDLD,  page 5.

User Base Address Definitions

_CODE = 0xd040
_DATA = 0xd920
"""


def hexrec(addr, payload, kind=0):
    raw = bytes([len(payload), addr >> 8, addr & 255, kind]) + bytes(payload)
    return ':' + (raw + bytes([(-sum(raw)) & 255])).hex().upper()


class MapParsing(unittest.TestCase):
    def test_good_map(self):
        m = mi.parse_map(GOOD_MAP)
        self.assertEqual(m['areas']['_CODE'], (0xD040, 2268))
        self.assertEqual(m['areas']['_DATA'], (0xD920, 275))
        self.assertEqual(m['modules'], [('app.rel', 'fileview')])
        self.assertEqual([o for _, o in m['libraries']], ['strcpy.rel', 'ui_session.rel'])

    def bad(self, text, msg):
        with self.assertRaises(mi.MapError) as cm:
            mi.parse_map(text)
        self.assertIn(msg, str(cm.exception))

    def test_not_a_map(self):
        self.bad('hello\n' + GOOD_MAP, 'not an ASlink map')
        self.bad('', 'not an ASlink map')

    def test_missing_code(self):
        t = GOOD_MAP.replace('_CODE                               0000D040    000008DC =        2268. bytes (REL,CON)\n', '')
        t = t.replace('     000008DC  l__CODE\n', '').replace('     0000D040  s__CODE\n', '')
        self.bad(t, 'missing _CODE')

    def test_hex_decimal_mismatch(self):
        self.bad(GOOD_MAP.replace('2268. bytes', '2269. bytes'), 'decimal')

    def test_truncated_area_row(self):
        self.bad(GOOD_MAP.replace('000008DC =        2268. bytes (REL,CON)', '000008DC ='), 'malformed area row')

    def test_non_hex_address(self):
        self.bad(GOOD_MAP.replace('_DATA                               0000D920', '_DATA                               0000D9G0'), 'malformed area row')

    def test_duplicate_area(self):
        dup = GOOD_MAP.replace('ASxxxx Linker V05.50.4-SDLD,  page 4.',
                               'Area                                    Addr        Size        Decimal Bytes (Attributes)\n'
                               '_DATA                               0000D900    00000001 =           1. bytes (REL,CON)\n'
                               'ASxxxx Linker V05.50.4-SDLD,  page 4.')
        self.bad(dup, 'duplicate area')

    def test_overlap(self):
        t = GOOD_MAP.replace('0000D920    00000113 =         275.', '0000D100    00000113 =         275.')
        t = t.replace('     0000D920  s__DATA', '     0000D100  s__DATA')
        self.bad(t, 'overlapping areas')

    def test_symbol_contradiction(self):
        self.bad(GOOD_MAP.replace('00000113  l__DATA', '00000114  l__DATA'), 'contradicts area size')
        self.bad(GOOD_MAP.replace('0000D920  s__DATA', '0000D810  s__DATA'), 'contradicts area address')

    def test_conflicting_symbol(self):
        self.bad(GOOD_MAP.replace('     0000DA33  s__INITIALIZED\n', '     0000DA33  s__INITIALIZED\n     0000D914  s__INITIALIZED\n'), 'conflicting symbol')

    def test_hidden_nonempty_area(self):
        # A nonempty area known only from l__ needs a start symbol.
        self.bad(GOOD_MAP.replace('00000000  l__INITIALIZER', '00000004  l__INITIALIZER'), 'no start symbol')
        m = mi.parse_map(GOOD_MAP.replace('00000000  l__INITIALIZED', '00000002  l__INITIALIZED'))
        self.assertEqual(m['areas']['_INITIALIZED'], (0xDA33, 2))

    def test_overflow(self):
        t = GOOD_MAP.replace('_DATA                               0000D920    00000113 =         275.',
                             '_DATA                               0000FFF0    00000113 =         275.')
        self.bad(t.replace('0000D920  s__DATA', '0000FFF0  s__DATA'), 'overflows')

    def test_symbol_derived_overflow(self):
        t = GOOD_MAP.replace('00000000  l__INITIALIZED', '00000020  l__INITIALIZED').replace('0000DA33  s__INITIALIZED', '0000FFF0  s__INITIALIZED')
        self.bad(t, 'symbol-derived area _INITIALIZED overflows')

    def test_module_sections(self):
        self.bad(GOOD_MAP.replace('app.rel                                   [ fileview ]', 'app.rel fileview'), 'malformed linked-module row')
        start = GOOD_MAP.index('Files Linked')
        end = GOOD_MAP.index('Libraries Linked')
        self.bad(GOOD_MAP[:start] + GOOD_MAP[end:], 'no Files Linked')


class HexParsing(unittest.TestCase):
    def test_round_trip(self):
        t = '\n'.join([hexrec(0xD040, [1, 2, 3]), ':00000001FF'])
        self.assertEqual(mi.parse_ihx(t), {0xD040: 1, 0xD041: 2, 0xD042: 3})

    def test_bad(self):
        good = hexrec(0xD040, [1, 2])
        for text, msg in [
            (good[:-2] + '00\n:00000001FF', 'checksum'),
            (good + '\n' + hexrec(0xD041, [9]) + '\n:00000001FF', 'overlapping'),
            (good, 'missing EOF'),
            (':ZZ\n:00000001FF', 'non-hex'),
            (':00000001FF\n' + good, 'after EOF'),
            (hexrec(0, [0], kind=9) + '\n:00000001FF', 'unknown record'),
            (good + '\n' + hexrec(0, [0], kind=1), 'malformed EOF'),
            (good + '\n' + hexrec(0x10, [], kind=1), 'malformed EOF'),
            (hexrec(0, [0], kind=2) + '\n:00000001FF', 'malformed extended'),
            (hexrec(0, [0, 0, 0], kind=4) + '\n:00000001FF', 'malformed extended'),
            (hexrec(0x10, [0, 0], kind=4) + '\n:00000001FF', 'malformed extended'),
            (hexrec(0, [0xd0, 0x40], kind=5) + '\n:00000001FF', 'malformed start'),
            (hexrec(4, [0, 0, 0xd0, 0x40], kind=5) + '\n:00000001FF', 'malformed start'),
            (hexrec(0, [0, 0, 0xd0, 0x40], kind=3) + '\n' + hexrec(0, [0, 0, 0xd0, 0x40], kind=5) + '\n:00000001FF', 'duplicate start'),
            (hexrec(0, [0, 0, 0xd0, 0x40], kind=5) + '\n' + hexrec(0, [0, 0, 0xd0, 0x40], kind=5) + '\n:00000001FF', 'duplicate start'),
            (hexrec(0, [0, 1], kind=4) + '\n' + hexrec(0, [1]) + '\n:00000001FF', 'out-of-range'),
            (hexrec(0xfff0, [0] * 32) + '\n:00000001FF', 'out-of-range'),
        ]:
            with self.assertRaises(ValueError) as cm:
                mi.parse_ihx(text)
            self.assertIn(msg, str(cm.exception))


    def test_records(self):
        t = '\n'.join([hexrec(0, [0x0d, 0x00], kind=2), hexrec(0x0040, [7]),
                       hexrec(0, [0, 0, 0xd0, 0x40], kind=5), ':00000001FF'])
        data, entry = mi.parse_ihx(t, with_entry=True)
        self.assertEqual((data, entry), ({0xD040: 7}, 0xD040))
        t = '\n'.join([hexrec(0, [0x0d, 0x00, 0x00, 0x40], kind=3), ':00000001FF'])
        self.assertEqual(mi.parse_ihx(t, with_entry=True)[1], 0xD040)


class Relocations(unittest.TestCase):
    def image(self, base, delta):
        # word ref to 0xD123, low byte of 0xD1F8, high byte of 0xD1F8, constant 0x55
        w = 0xD123 + delta
        lo = (0xD1F8 + delta) & 255
        hi = (0xD1F8 + delta) >> 8
        return {base + delta + i: v for i, v in enumerate([0xCD, w & 255, w >> 8, 0x3E, lo, 0x3E, hi, 0x55])}

    def test_classification(self):
        base = self.image(0xD040, 0)
        r = mi.classify_relocations(base, {d: self.image(0xD040, d) for d in mi.SHIFTS}, sites=True)
        self.assertEqual((r['word'], r['low_byte'], r['high_byte'], r['unclassified']), (1, 1, 1, 0))
        self.assertTrue(r['layout_stable'])
        pred = mi.predict_shift(base, r['sites'], 0x200)
        self.assertEqual(pred, self.image(0xD040, 0x200))
        with self.assertRaises(ValueError):
            mi.predict_shift(base, r['sites'], 0x30)

    def test_unexplained_and_layout(self):
        base = self.image(0xD040, 0)
        bent = {d: dict(self.image(0xD040, d)) for d in mi.SHIFTS}
        bent[0x10][0xD040 + 0x10 + 7] = 0x56  # constant changed only in one link
        r = mi.classify_relocations(base, bent)
        self.assertEqual(r['unclassified'], 1)
        moved = {d: {a + 1: v for a, v in self.image(0xD040, d).items()} for d in mi.SHIFTS}
        self.assertFalse(mi.classify_relocations(base, moved)['layout_stable'])


class AsmLiterals(unittest.TestCase):
    def test_scan(self):
        text = '\n'.join([
            '\tcall\t0xd010', '\tjp\t0xd030 ; tail call', '\tld\thl, #0xcc40', '\tcall\t0x3018',
            '; call 0xd020 comment only', '\t.area _CODE', '\t.dw 0xd020', '\tld\ta, #0x0a', '\tld\thl, #0xd123',
            '\tld\thl, #0xa005', '\tld\thl, #0x9800', '\tld\thl, #_label', '\tld\thl, #0x00d010'])
        self.assertEqual(mi.scan_asm_literals(text), {'arena_absolute': 1, 'bridge': 3, 'kernel_wram': 1,
                                                      'sram': 1, 'syscall_gate': 1, 'vram': 1})


class Footprint(unittest.TestCase):
    def test_sdcc(self):
        areas = {'_CODE': (0xD040, 0x100), '_DATA': (0xD140, 0x20), '_INITIALIZED': (0xD160, 4),
                 '_INITIALIZER': (0xD164, 4), '_HRAM': (0xD168, 0)}
        fp = mi.sdcc_footprint(areas, payload_len=0x164)
        self.assertEqual(fp['code_bytes'], 0x100)
        self.assertEqual(fp['uninitialized_data_bytes'], 0x20)
        self.assertEqual(fp['initialized_data_bytes'], 4)
        self.assertEqual(fp['initializer_shadow_bytes'], 4)
        self.assertEqual(fp['linked_high_water_bytes'], 0x168)
        self.assertEqual(fp['loaded_high_water_bytes'], 0x164)
        self.assertEqual(fp['zero_tail_not_on_disk_bytes'], 0)
        self.assertEqual(fp['arena_tail_free_bytes'], 4096 - 0x168)
        self.assertEqual(fp['bridge_used_bytes'], 39)
        fp = mi.sdcc_footprint({'_CODE': (0xD040, 0x10), '_DATA': (0xD050, 0x100)}, payload_len=0x50)
        self.assertEqual(fp['zero_tail_not_on_disk_bytes'], 0x100)

    def test_gbx_loader_rules(self):
        def gbx(n, extra=0, flag=0, length=None, tail=b''):
            L = n if length is None else length
            return b'GBX\x04' + L.to_bytes(2, 'little') + bytes([extra, flag]) + bytes(n) + tail
        ok = mi.gbx_header(gbx(4096))
        self.assertTrue(ok['spawnable_child'])
        self.assertFalse(mi.gbx_header(gbx(4097, extra=1))['spawnable_child'])
        self.assertTrue(mi.gbx_header(gbx(100, flag=3))['spawnable_foreground'])
        self.assertFalse(mi.gbx_header(gbx(100, flag=3))['spawnable_child'])
        self.assertEqual(mi.gbx_header(gbx(0x6000, extra=5))['extra_banks'], 5)
        self.assertEqual(mi.gbx_header(gbx(8192, extra=1, flag=2))['flag'], 2)
        for blob, msg in [
            (b'GBX\x04\x01\x00\x00', 'not a GBX/4'),
            (gbx(0), 'payload must be'),
            (gbx(0x6001, extra=6), 'payload must be'),
            (gbx(10, flag=4), 'unknown GBX flag'),
            (gbx(10, extra=6), 'more than five'),
            (gbx(4097), 'extra bank count'),
            (gbx(4096, extra=1), 'extra bank count'),
            (gbx(5000, extra=1, flag=1), 'single bank'),
            (gbx(5000, extra=1, flag=3), 'single bank'),
            (gbx(100, flag=2), 'exactly one extra'),
            (gbx(10, length=9), 'length field'),
            (gbx(10, tail=b'\0'), 'length field'),
        ]:
            with self.assertRaises(ValueError) as cm:
                mi.gbx_header(blob)
            self.assertIn(msg, str(cm.exception))

    def test_all_factory_images_pass_loader_rules(self):
        for p in sorted((ROOT / 'apps').iterdir()):
            b = p.read_bytes()
            if b[:3] == b'GBX':
                mi.gbx_header(b)

    def test_header_and_reservation(self):
        blob = b'GBX\x04' + (5).to_bytes(2, 'little') + b'\x00\x01' + bytes(5)
        h = mi.gbx_header(blob)
        self.assertEqual((h['flag'], h['extra_banks']), (1, 0))
        self.assertEqual(mi.current_reservation(h), (1, 4096))
        self.assertEqual(mi.current_reservation({'flag': 2, 'extra_banks': 1}), (2, 8192))
        self.assertEqual(mi.current_reservation({'flag': 0, 'extra_banks': 2}), (3, 12288))
        with self.assertRaises(ValueError):
            mi.gbx_header(blob + b'x')
        with self.assertRaises(ValueError):
            mi.gbx_header(b'GBX\x03' + blob[4:])


class Extents(unittest.TestCase):
    def test_first_fit_coalesce_and_banks(self):
        p = mi.ExtentPool((1, 2), granularity=16)
        a, b, c = p.alloc(1000), p.alloc(1000), p.alloc(1000)
        self.assertEqual(p.used[a][:2], (1, 0))
        self.assertEqual(p.used[c][:2], (1, 2016))
        self.assertIsNone(p.alloc(4097))
        self.assertIsNone(p.alloc(0))
        d = p.alloc(3000)
        self.assertEqual(p.used[d][0], 2)  # no spanning: lands in bank 2
        p.release(b)
        p.release(a)
        self.assertEqual(p.free[1][0], (0, 2016))  # coalesced
        p.release(c)
        self.assertEqual(p.free[1], [(0, 4096)])
        with self.assertRaises(KeyError):
            p.release(c)

    def test_fragmentation_failure(self):
        p = mi.ExtentPool((1,), granularity=16)
        hs = [p.alloc(1024) for _ in range(4)]
        p.release(hs[0]); p.release(hs[2])
        self.assertEqual(p.total_free(), 2048)
        self.assertEqual(p.largest_hole(), 1024)
        self.assertIsNone(p.alloc(1500))  # enough aggregate bytes, no hole

    def test_count_bounds(self):
        b = mi.count_bounds([3000, 3000, 3000], (1, 2), 16)
        self.assertEqual(b, {'achievable_smallest_first': 2, 'upper_bound_by_bytes': 2})
        # 2,112-byte extents: bytes allow three in 8 KiB, bank boundaries allow two.
        b = mi.count_bounds([2100] * 3, (1, 2), 16)
        self.assertEqual(b, {'achievable_smallest_first': 2, 'upper_bound_by_bytes': 3})
        self.assertEqual(mi.count_bounds([], (1,), 16)['upper_bound_by_bytes'], 0)

    def test_best_fit(self):
        p = mi.ExtentPool((1,), granularity=16, policy='best')
        hs = [p.alloc(n) for n in (512, 64, 256, 64, 1024)]
        p.release(hs[0]); p.release(hs[2])
        h = p.alloc(200)
        self.assertEqual(p.used[h][1], 576)  # 256-byte hole, not the first 512
        with self.assertRaises(ValueError):
            mi.ExtentPool((1,), policy='worst')


class Catalog(unittest.TestCase):
    def test_coverage(self):
        names = set(mi.recipe_names())
        gbx = {p.name for p in (ROOT / 'apps').iterdir() if p.is_file() and p.read_bytes()[:3] == b'GBX'}
        self.assertEqual(names, gbx)
        self.assertEqual(len(gbx), mi.CURRENT_PROGRAMS)
        manifest = {f['name'] for f in json.loads((ROOT / 'dist' / 'ROM-MANIFEST.json').read_text())['files']}
        self.assertEqual(manifest, gbx)
        for n in names | set(mi.HOOKS):
            self.assertIn(n, mi.CATEGORY, n)

    def test_flags_match_family(self):
        want = {**{n: 1 for n in [*mi.SDCC_PLAIN, *mi.SDCC_ARGV] if n not in mi.LEADERS},
                **{n: 3 for n in mi.LEADERS}, **{n: 2 for n in mi.SDCC_GROUP},
                **{n: 0 for n in [*mi.CC_SUBSET, *mi.CC_BANKED, *mi.ASM_EXAMPLES, *mi.ASM_BANKED]}}
        for n, flag in want.items():
            self.assertEqual(mi.gbx_header((ROOT / 'apps' / n).read_bytes())['flag'], flag, n)

    def test_committed_report(self):
        # CURRENT_REPORT describes today's apps/. Older reports are kept as
        # historical baselines (M0 = 0.7.4 checkpoint, before M1a rebuilt
        # the startup-header users; M1a, before M1b rebuilt the process-table
        # clients) and are checked for consistency only.
        for name in (mi.CURRENT_REPORT, *mi.BASELINE_REPORTS):
            self.check_report(ROOT / 'docs' / 'benchmarks' / name, current=name == mi.CURRENT_REPORT)

    def check_report(self, path, current):
        r = json.loads(path.read_text())
        self.assertTrue(r['totals']['all_match_committed'])
        self.assertTrue(r['totals']['all_match_rom_manifest'])
        # Baselines before notes hold 64 programs, later ones and the current
        # report 66.
        want = mi.CURRENT_PROGRAMS if current else mi.BASELINE_PROGRAMS_BY_REPORT.get(path.name, mi.BASELINE_PROGRAMS)
        self.assertEqual(r['totals']['gbx_executables'], want)
        for n, rec in r['executables'].items():
            if current:
                self.assertEqual(hashlib.sha256((ROOT / 'apps' / n).read_bytes()).hexdigest(), rec['sha256'], n)
            self.assertLessEqual(rec['footprint']['disk_payload_bytes'], rec['current_runtime_reservation_bytes'], n)
            if rec['family'].startswith('sdcc') and 'members' not in rec:
                fp = rec['footprint']
                self.assertTrue(rec['relocations']['layout_stable'], n)
                self.assertEqual(rec['relocations']['unclassified'], 0, n)
                self.assertEqual(fp['disk_payload_bytes'] + fp['zero_tail_not_on_disk_bytes'], fp['loaded_high_water_bytes'], n)
                self.assertLessEqual(fp['linked_high_water_bytes'], 4096, n)
        self.assertNotIn('/home/', path.read_text())


@unittest.skipUnless(HAVE_SDCC, 'SDCC unavailable')
class RealToolchain(unittest.TestCase):
    def test_sdcc_inventory_and_third_base_prediction(self):
        from c_sdk.sdcc_build import build
        for name, src, argv in [('echo', 'sdcc/echo.c', False), ('sdargs', 'sdcc/args.c', True),
                                ('fileview', 'sdcc/fileview.c', False), ('gsh', 'sdcc/gsh.c', False)]:
            seen = {}

            def inspect(ctx):
                from c_sdk import gbx
                img=gbx.parse(ctx['linked'].gbx())
                offsets=sorted({min(d,4096-img.mem_len) for d in (0x10,0x100,0x200)})
                seen.update(ok=all(gbx.load(ctx['linked'].gbx(),0xd000+d)==ctx['image_at'](0xd000+d,f'at{d:x}').memory for d in offsets),
                            map=mi.parse_map(ctx['map']))
            data = build(ROOT / 'c_sdk' / src, COMPILER, argv, inspect=inspect)
            plain = build(ROOT / 'c_sdk' / src, COMPILER, argv)
            self.assertEqual(data, plain, 'inspect hook changed output')
            committed = (ROOT / 'apps' / name).read_bytes()
            if name == 'gsh':
                from c_sdk.process_sdk import pack_leader
                data = pack_leader(data)
            self.assertEqual(data, committed, name)
            self.assertTrue(seen['ok'], name + ': relocation sites failed to predict an independent link')
            fp = mi.sdcc_footprint(seen['map']['areas'], mi.gbx_header(committed)['payload_bytes'])
            self.assertEqual(fp['disk_payload_bytes'] + fp['zero_tail_not_on_disk_bytes'], fp['loaded_high_water_bytes'])

    def test_cc_subset_split(self):
        from c_sdk.cc import compile_file
        for name in ('basename', 'cfile', 'true'):
            (blob, part), = mi.build_cc([mi.CC_SUBSET[name]])
            self.assertEqual(blob, (ROOT / 'apps' / name).read_bytes())
            self.assertEqual(blob, compile_file(mi.CC_SUBSET[name]))
            self.assertEqual(part['code_bytes'] + part['initialized_data_bytes'] + part['zero_data_on_disk_bytes'], mi.gbx_header(blob)['mem_len'])
        self.assertGreater(mi.build_cc([mi.CC_SUBSET['cfile']])[0][1]['kalloc_sites'], 0)


if __name__ == '__main__':
    print('SDCC:', 'available' if HAVE_SDCC else 'SKIP (compiler-backed cases not validated)')
    unittest.main(argv=[sys.argv[0], '-v'])
