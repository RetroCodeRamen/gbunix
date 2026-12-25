"""Build disposable GBUFS qualification saves or inspect a returned image offline."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.save_tool import MAP, REC, addr, capacity, import_file, inspect
from tools.version import BOOT_VERSION, VERSION

DIST = Path(__file__).resolve().parents[1] / 'dist'
ROUNDS = 8
RAW = bytes(range(256)) * 4 + b'!'
ROWS = b'pear\napple\npear\nlime\n' * 8
SORTED = b'apple\nlime\npear\n'
LOG = b'start\n' + b''.join(f'{i}\n'.encode() for i in range(1, ROUNDS + 1))


def fixtures(kib):
    # The existing sh stops on nonzero status. Only publish a round number
    # after both byte comparisons and the early-close workload succeed.
    verify = ['cmp qraw qcopy', 'cmp qexpect quniq', 'cmp qfirst qhead']
    lines = ['echo pending >qcheck', 'echo start >qlog',
             'cat /boot/version >qver', 'cmp qversion qver']
    for i in range(1, ROUNDS + 1):
        lines.extend(['cat qraw | cat >qcopy', 'sort qrows | uniq >quniq',
                      'cat qrows | head -1 >qhead', *verify,
                      f'echo {i} >>qlog', f'echo Round {i} OK'])
    lines.extend(['cmp qdone qlog', 'echo QA COMPLETE'])
    check = ['echo pending >qcheck', 'cmp qdone qlog', *verify,
             'cat /boot/version >qver', 'cmp qversion qver',
             f'echo checked {kib} >qcheck', 'echo CHECK COMPLETE']

    def script(commands):
        assert all(len(line) <= 37 for line in commands)
        return ('\n'.join(commands) + '\n').encode('ascii')

    return {'qraw': RAW, 'qrows': ROWS, 'qexpect': SORTED, 'qfirst': b'pear\n',
            'qdone': LOG, 'qversion': BOOT_VERSION.encode(),
            'qa': script(lines), 'check': script(check)}


def generate(kib):
    from tests.test import CPU

    if kib not in (32, 128):
        raise ValueError('Select 32 or 128 KiB')

    class Cartridge(CPU):
        def write(self, a, v):
            if 0x4000 <= a < 0x6000:
                v &= kib // 8 - 1
            super().write(a, v)

    image = Cartridge().boot().sram[:kib * 1024]
    cap = capacity(image)
    assert cap == (kib // 8 - 1) * 16
    for name, data in fixtures(kib).items():
        image = import_file(image, name, data)
    # Move the three blocks of qraw across the last bank boundary.
    # The final byte range lives in the very last allocatable block.
    files, _, errors = inspect(image)
    assert not errors
    slot = next(i for i, (name, _, _) in files.items() if name == 'qraw')
    pointer = REC + slot * 64 + 12
    old = image[pointer]
    targets = (cap - 16, cap - 15, cap)
    for new, link in zip(targets, (*targets[1:], 0)):
        assert old and not image[MAP + new - 1]
        src, dst = addr(old), addr(new)
        image[dst:dst + 512] = image[src:src + 512]
        image[dst + 509:dst + 511] = bytes((link, link ^ 255))
        image[MAP + new - 1] = 1
        image[MAP + old - 1] = 0
        old = image[src + 509]
        image[src:src + 512] = bytes(512)
    image[pointer] = targets[0]
    files, _, errors = inspect(image)
    assert not old and not errors and files[slot][2] == RAW
    return image


def report(image):
    """A saved result cannot attest to a physical power cycle or LCD test."""
    kib = len(image) // 1024
    result = dict(version=VERSION, image_kib=kib, sha256=hashlib.sha256(image).hexdigest(),
                  passed=False, errors=[], rounds_completed=0)
    errors = result['errors']
    try:
        cap = capacity(image)
        if kib not in (32, 128) or cap != (kib // 8 - 1) * 16:
            raise ValueError('Wrong save geometry')
        files, blocks, issues = inspect(image)
    except ValueError as exc:
        errors.append(str(exc))
        return result
    errors.extend(issues)
    result.update(blocks_used=len(blocks), blocks_total=cap)
    home = {name: data for name, parent, data in files.values() if parent == 4}
    expected = fixtures(kib)
    expected.update(qcopy=RAW, quniq=SORTED, qhead=b'pear\n', qlog=LOG,
                    qver=expected['qversion'], qcheck=f'checked {kib}\n'.encode())
    for name, data in expected.items():
        if home.get(name) != data:
            errors.append(f"/home/{name} missing or changed")
    log = home.get('qlog', b'').splitlines()
    if log[:1] == [b'start']:
        for i, line in enumerate(log[1:ROUNDS + 1], 1):
            if line != str(i).encode():
                break
            result['rounds_completed'] = i
    if image[4] == 0xa5:
        errors.append('Native session still marked active, exit to recovery before export')
    result['passed'] = not errors
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--build', action='store_true', help='create both factory test images')
    action.add_argument('--check', type=Path, help='inspect a save without modifying it')
    args = parser.parse_args()
    if args.build:
        for kib in (32, 128):
            path = DIST / f'gbunix-{VERSION}-qa-{kib}k.sav'
            path.write_bytes(generate(kib))
            print(path)
    else:
        result = report(args.check.read_bytes())
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
