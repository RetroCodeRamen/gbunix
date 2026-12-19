"""Exercise visible directory entries, including the final writable record."""
import json
from tests.test import CPU, P
from tests.test_slice import abi
from tools.save_tool import N, import_file, inspect

names = [f['name'] for f in json.loads((P/'dist/ROM-MANIFEST.json').read_text())['files']]
usrbin = 117
image = CPU().boot().sram
# Dense worst case for the first-byte filter. Include an exact basename in
# the wrong directory and a prefix of an immutable name in the right one.
image = import_file(image, 'sort', b'home')
image = import_file(image, 'sor', b'prefix', usrbin)
while len(inspect(image)[0]) < N - 2:
    n = len(inspect(image)[0])
    image = import_file(image, f's{n:010d}', b'x', usrbin)
image = import_file(image, 'sort', b'last', usrbin)
c = CPU(image).boot()
assert abi(c, 6, path='/usr/bin/sort') == (N - 1, 0)
assert abi(c, 6, path='/home/sort') == (0, 0)
assert abi(c, 6, path='/usr/bin/sor') == (1, 0)
assert abi(c, 6, path='/usr/bin/sortX')[1]
assert abi(c, 6, path='/usr/bin/Sort')[1]


def listing():
    start, result = 0, {}
    while True:
        sp = c.sp
        for word in (0xc800, start, usrbin):
            c.push(word)
        c.runfunc('sd_dirnext')
        c.sp += 6
        idx = c.pair(1)
        assert c.sp == sp and (c.rombank, c.bank) == (1, 0)
        if idx == 0xffff:
            return result
        assert start <= idx < 255
        name = bytes(c.m[0xc800:0xc80d]).split(b'\0')[0].decode()
        assert name not in result
        result[name] = idx
        start = idx + 1


visible = listing()
assert len(visible) == N - 3 + len(names)
assert visible['sort'] == N - 1 and visible['sor'] == 1
for i, name in enumerate(names):
    if name != 'sort':
        assert visible[name] == N + 64 + i, name
assert c.command('rm /usr/bin/sort') == 'Removed.'
assert 'sort' not in listing()
assert abi(c,6,path='/rom/usr/bin/sort')==(N+64+names.index('sort'),0)
assert not inspect(c.sram)[2]
print('PASS: dense 112-record lookup, final-slot shadow and removal, first-byte collisions, prefix, case, iterator')
