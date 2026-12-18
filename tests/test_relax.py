"""Check signed SM83 branch limits and relocation of calls and literal data."""
from c_sdk.cc import shorten_branches
from c_sdk.app_sdk import App, BASE

for absolute, relative in ((0xc3, 0x18), (0xc2, 0x20), (0xca, 0x28), (0xd2, 0x30), (0xda, 0x38)):
    for displacement in (-129, -128, -127, 0, 126, 127, 128):
        app = App()
        if displacement < 0:
            app.label('target')
            app.emit(*bytes(-displacement - 2))
        site = len(app.code)
        app.address(absolute, 'target')
        if displacement >= 0:
            app.emit(*bytes(displacement))
            app.label('target')
        app.address(0xcd, 'data')
        app.address(0x21, 'data')
        app.address(0xcd, 0x3000)
        app.label('data')
        app.emit(0xc3, 0xca, 0xc2)
        shorten_branches(app)
        raw = app.raw()
        if -128 <= displacement <= 127:
            assert raw[site:site+2] == bytes((relative, displacement & 255))
        else:
            assert raw[site] == absolute
            assert int.from_bytes(raw[site+1:site+3], 'little') == app.labels['target']
        ptr = (BASE + len(raw) - 3).to_bytes(2, 'little')
        assert raw[-12:] == b'\xcd' + ptr + b'\x21' + ptr + b'\xcd\x00\x30\xc3\xca\xc2'
print('PASS: JP/JR signed boundaries, relocated calls and pointers, literal opcodes, absolute syscalls')
