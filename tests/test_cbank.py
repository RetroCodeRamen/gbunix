from tools.version import VERSION as _TV, BANNER as _TB
from c_sdk import gbx
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU
from tools.save_tool import import_file,inspect
from c_sdk.cc import compile_file
from c_sdk.app_sdk import pack_banked,upper_hook
P=Path(__file__).resolve().parent.parent
sources=[P/'c_sdk/banked_examples'/n for n in ('main.c','second.c','third.c')]
app=pack_banked([gbx.load(compile_file(p,overlay=i!=0)) for i,p in enumerate(sources)])
from c_sdk.banked_cc import compile_banked
assert compile_banked(sources,True)==(P/'apps/cbank').read_bytes()
s=bytearray((P/'dist'/('gbunix-'+_TV+'-demo.sav')).read_bytes());c=CPU(s).boot();expect='hello\nC bank 2\nC bank 3 read OK\nC bank 2 restored\nC bank 1 restored';assert c.command('cbank hello')==expect;assert not any(c.m[0xc090:0xc0a0:4]);assert c.wbank==1 and c.m[0xcb6c]==0
assert c.command('patch stage /lib/putc.hook upper')=='Patch staged.';assert c.command('patch commit /lib/putc.hook')=='Patch active.';assert c.command('cbank hello')==expect.upper();assert c.wbank==1;assert not inspect(c.sram)[2]
with TemporaryDirectory() as t:
 p=Path(t)/'invalid.c';p.write_text('int main(int argc,char **argv){return argc;}')
 try:compile_file(p,overlay=True)
 except ValueError:pass
 else:raise AssertionError('overlay argc must reject')
print('PASS: independently compiled 3-bank C application, deterministic output, argv in primary, nested far call status, invalid bank rejection, filesystem read in bank 3, hooks from C banks, cleanup and overlay signature validation.')
