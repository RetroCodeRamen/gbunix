from tests.test import CPU
from tools.save_tool import import_home,inspect,addr
from tests.test_slice import abi
from tests.test_chains import read
c=CPU().boot();original=bytes(c.sram);p=bytes(range(256))*30;s=import_home(original,'big.bin',p);assert bytes(c.sram)==original;assert not inspect(s)[2]
c=CPU(s).boot();assert abi(c,0,path='big.bin')==(0,0);assert b''.join(read(c,250) for _ in range(31))==p
assert not inspect(c.sram)[2];c.sram[addr(1)+509]=1;assert any('link complement' in e for e in inspect(c.sram)[2]);c.sram[addr(1)+510]=254;assert any('cyclic' in e for e in inspect(c.sram)[2]);print('PASS: offline import, 7,680-byte actual ROM ABI read, unchanged input, chain integrity/cycle detection.')
