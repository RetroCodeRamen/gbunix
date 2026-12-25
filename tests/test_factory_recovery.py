"""Trusted factory entry, corrupt archive, safe repair, and explicit install PATH."""
from tools.version import VERSION as _TV, BANNER as _TB, BOOT_VERSION as _BV
import json
from pathlib import Path
from tests.test import sym,rom,P
from tools.benchmark_maintenance import Bench
from tools.save_tool import import_file,import_local_bin,local_bin,inspect,record,N
from kernel.state import INIT_REASON,INIT_READY,RECOVERY_ACTIVE,NATIVE_ACTIVE,GROUP_ACTIVE
from c_sdk.app_sdk import App,PUTS

def config(save,txt):
    return import_file(save,'init.conf',txt,115)
def run_to_recovery(c):
    c.seed('recovery')
    c.push(0xff80)
    c.pc=sym['execute']
    c.until(sym['stdin_poll'],maxsteps=6000000)
    assert c.m[RECOVERY_ACTIVE]==1 and c.m[0xcb19]==1
    assert c.m[NATIVE_ACTIVE] and not c.m[GROUP_ACTIVE]
    assert (c.rombank,c.bank,c.wbank)==(1,0,1)
    assert c.text().startswith('Factory recovery')
    return c
def leave(c):
    c.seed('exit');c.pc=sym['stdin_submit'];c.until(0xff80,maxsteps=6000000)
def native_message(msg):
    a=App();a.address(0x21,'msg');a.address(0xcd,PUTS)
    a.emit(0xaf,0xc9);a.text('msg',msg)
    return a.finish()

shadow=native_message('WRITABLE SHADOW')
blank=Bench().boot().sram
s=import_file(blank,'gsh',shadow,117)
s=import_file(s,'recovery',shadow,117)
# Default boot follows the editable canonical shell, factory mode bypasses it.
c=Bench(s);c.until(sym['main'],maxsteps=6000000)
assert c.m[INIT_REASON]==7 and c.text().endswith('Init: recovery.')
c=Bench(config(s,b'shell=factory'));c.until(sym['stdin_poll'],maxsteps=6000000)
assert c.text().startswith('G-Shell ready.')
c=Bench(config(s,b'shell=/usr/bin/gsh'));c.until(sym['main'],maxsteps=6000000)
assert c.m[INIT_REASON]==7 and c.text().endswith('Init: recovery.')
# Factory-only command works in deliberate factory mode, bypassing the
# shadow and covered hooks; the app cannot recursively launch code.
c=Bench(s).boot()
c.command('patch safe')
c=run_to_recovery(c)
before=bytes(c.sram)
for cmd,expected in [('status','Boot reason'),('cat /boot/version',_BV),
                     ('cat /dev/zero','Output limit'),('ls /home','(empty)'),('gsh','Unknown')]:
    c.submit(cmd);assert expected in c.text(),(cmd,c.text())
assert bytes(c.sram)==before
c.submit('restore yes')
assert 'Factory boot set.' in c.text()
assert any(data==b'shell=factory' for _,_,data in inspect(c.sram)[0].values())
leave(c)
assert not c.m[RECOVERY_ACTIVE] and not c.m[NATIVE_ACTIVE] and c.sp==0xd000
assert c.m[0xcb19] and c.command('sdhello').startswith('Native apps blocked.')
# Pending invalid journal remains write-blocked. Inspect only; repair refuses.
bad=bytearray(blank);bad[0x1e05]=0xa9
c=Bench(bad).boot();assert c.m[0xcb27]
c=run_to_recovery(c);before=bytes(c.sram)
c.submit('restore yes');assert 'Restore refused' in c.text()
assert bytes(c.sram)==before
leave(c)
assert c.m[0xcb27] and c.m[0xcb19] and not c.m[RECOVERY_ACTIVE]
# The trusted entry verifies its record and actual loaded bytes.
manifest=json.loads((P/'dist/ROM-MANIFEST.json').read_text())['files']
i=next(i for i,f in enumerate(manifest) if f['name']=='recovery')
extent=manifest[i];index=32768+8+20*i
for mode,at in [('header',32768),('name',index),('extent',index+12),
                ('GBX',extent['offset']),('payload',extent['offset']+extent['bytes']-1)]:
    image=bytearray(rom);image[at]^=1
    c=Bench(bytearray(blank));c.rom=image;c.m[:32768]=image[:32768];c.boot()
    assert 'Invalid executable.' in c.command('recovery'),(mode,c.text())
    assert not c.m[NATIVE_ACTIVE] and not c.m[RECOVERY_ACTIVE]
    assert c.m[0xcb19] and (c.rombank,c.bank,c.wbank)==(1,0,1)
    assert not any(c.m[0xc090:0xc0a0:4])
    assert c.command('echo recovery')=='recovery'
# Local PATH is explicit and leaves factory/legacy files intact.
old=bytes(import_file(blank,'hello',native_message('LEGACY'),117))
out=import_local_bin(old,'hello',native_message('LOCAL'))
assert bytes(old)!=bytes(out) and not inspect(out)[2]
assert len([i for i in range(N) if record(out,i)[0]])==5
assert any(name=='hello' and parent==117 for name,parent,data in inspect(out)[0].values())
c=Bench(out);c.until(sym['stdin_poll'],maxsteps=6000000)
c.submit('hello');assert c.text().endswith('LOCAL')
c.submit('/usr/bin/hello');assert c.text().endswith('LEGACY')
s=import_file(out,'test.sh',b'hello\n');c=Bench(s);c.until(sym['stdin_poll'],maxsteps=6000000)
c.submit('sh test.sh');assert 'LOCAL' in c.text()
for conflict in (import_file(blank,'usr',b'file',255),import_file(blank,'local',b'file',116)):
    before=bytes(conflict)
    try:local_bin(conflict)
    except ValueError:pass
    else:raise AssertionError('path conflict was not refused')
    assert bytes(conflict)==before
# Existing local directory is reused, duplicate name refused, original intact.
out2=import_local_bin(out,'sdhello',native_message('OTHER'))
assert sum(bool(record(out2,i)[0]) for i in range(N))==6
try:import_local_bin(out,'hello',shadow)
except ValueError:pass
else:raise AssertionError('duplicate replaced')
print('PASS: editable default, immutable factory option and trusted recovery despite writable shadow; corrupt index/payload; faulted journal immutability; bounded reads, restore/exit, explicit local install and both shell PATH resolvers.')
