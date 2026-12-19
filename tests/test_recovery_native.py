"""Automatic immutable recovery repairs GBUFS and reboots without erasing it."""
from tests.test import CPU,sym
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file,inspect
from kernel.state import INIT_REASON,RECOVERY_ACTIVE,INIT_READY
base=CPU().boot().sram
s=import_file(base,'init.conf',b'shell=/missing',115)
c=Bench(s);c.until(sym['stdin_poll'],maxsteps=6000000)
assert c.m[INIT_REASON]==6 and c.m[RECOVERY_ACTIVE]
for cmd,expected in [
 ('mkdir repair','Saved'),('cd repair','/home/repair'),('touch note','Saved'),
 ('write note abc','Saved'),('append note def','Saved'),('cat note','abcdef'),
 ('rename note fixed','Renamed'),('cat fixed','abcdef'),('rmdir .','rmdir refused'),
 ('df','blocks'),('write /rom/boot/version x','Write refused'),
 ('mkdir temp','Saved'),('rmdir temp','Removed'),('ls','fixed'),
 ('reboot no','Type reboot yes'),('restore yes','Factory boot set.')]:
    c.submit(cmd);assert expected in c.text(),(cmd,c.text())
before=bytes(c.sram)
c.submit('reboot yes')
assert c.m[INIT_REASON]==2 and c.m[INIT_READY] and not c.m[RECOVERY_ACTIVE]
records,_,errors=inspect(c.sram);assert not errors
assert any(n=='fixed' and data==b'abcdef' for n,_,data in records.values())
assert any(n=='init.conf' and data==b'shell=factory' for n,_,data in records.values())
# Manual B remains the explicit ROM-monitor path even on an invalid config.
d=Bench(s).boot();assert d.m[INIT_REASON]==3 and not d.m[RECOVERY_ACTIVE]
print('PASS: automatic native failure recovery, editable GBUFS, protected /rom, CAS append, directory repair, confirmation and nondestructive reboot.')
