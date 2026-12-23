"""Package isolated cartridge pairs and a Python-only save reader for field tests."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools.qualify import DIST, VERSION, generate


def package(path):
    root = DIST.parent
    standard = f'gbunix-{VERSION}.gbc'
    entries = {
        'README.md': (root / 'docs/HARDWARE-QUALIFICATION.md').read_bytes(),
        'tools/__init__.py': b'',
        'tools/qualify.py': (root / 'tools/qualify.py').read_bytes(),
        'tools/save_tool.py': (root / 'tools/save_tool.py').read_bytes(),
        # qualify.py and save_tool.py read the public number (C-027f P6).
        'tools/version.py': (root / 'tools/version.py').read_bytes(),
        'VERSION': (root / 'VERSION').read_bytes(),
        # The host validator decodes original VFS records from this copy.
        'dist/' + standard: (DIST / standard).read_bytes(),
    }
    for kib, suffix in ((32, '-32k'), (128, '')):
        rom = (DIST / f'gbunix-{VERSION}{suffix}.gbc').read_bytes()
        save = (DIST / f'gbunix-{VERSION}-qa-{kib}k.sav').read_bytes()
        assert save == generate(kib) and rom[0x149] == (3 if kib == 32 else 4)
        stem = f'cartridge/GBUQ{kib}'
        entries[stem + '.gbc'] = rom
        entries[stem + '.sav'] = save
    with ZipFile(path, 'w') as archive:
        for name, data in entries.items():
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


if __name__ == '__main__':
    package(DIST / f'gbunix-{VERSION}-hardware.zip')
