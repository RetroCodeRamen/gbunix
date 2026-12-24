from tools.version import VERSION as _TV, BANNER as _TB
from c_sdk import gbx
from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU
from c_sdk.app_sdk import examples
from tools.save_tool import import_file
from c_sdk.cc import compile_file
from c_sdk.ihx2gbx import convert
P=Path(__file__).resolve().parent.parent
s=bytearray((P/'dist'/('gbunix-'+_TV+'-demo.sav')).read_bytes())
c=CPU(s).boot();assert c.command('fmtdemo')=='Value:-3276\n65535 beef BEEF % !'
with TemporaryDirectory() as t:
 p=Path(t)/'fmt.c'
 p.write_text('''#include <stdio.h>
int main(void) { char b[16];int i=0; if(sprintf(b,"%d:%s",-1,"ok")!=5)return 1;puts(b);if(snprintf(b,1,"abc")!=3 || b[0])return 2; if(snprintf(0,0,"%u",65535)!=5)return 3; if(printf("%d %u %c %%\\n",0,1,65)!=8)return 4;return 0;}''')
 app=compile_file(p);c=CPU(import_file(s,'fmt',app,117)).boot();assert c.command('fmt')=='-1:ok\n0 1 A %',c.text()
 for expr in ('printf(argv[1]);','printf("%f",1);','printf("%s");','printf("%d",1,2);'):
  p.write_text('#include <stdio.h>\nint main(int argc,char **argv){'+expr+'return 0;}')
  try:compile_file(p)
  except ValueError:pass
  else:raise AssertionError(expr)
 # Check unsupported file modes and access direction through stdio.
 p.write_text('''#include <stdio.h>
int main(void){FILE *f; if(fopen("sample.txt","r+"))return 1;f=fopen("sample.txt","r");if(!f)return 2;if(fputc('X',f)!=EOF||!ferror(f))return 3;clearerr(f);if(ferror(f)||fgetc(f)!='a')return 4;fclose(f);f=fopen("readonlyt","w");if(!f)return 5;if(fgetc(f)!=EOF||!ferror(f))return 6;clearerr(f);if(fputc('Z',f)!='Z')return 7;fclose(f);puts("Access OK");return 0;}''')
 app=compile_file(p);c=CPU(import_file(s,'access',app,117)).boot();assert c.command('access')=='Access OK',c.text()
# External linker output adapter: round-trip real independent native code through Intel HEX.
def rec(kind,a,p=b''):
 b=bytes([len(p),a>>8,a&255,kind])+p;return ':'+(b+bytes([-sum(b)&255])).hex()
code=gbx.load(examples()['hello']);ihx='\n'.join([rec(0,0xd000+i,code[i:i+16]) for i in range(0,len(code),16)]+[rec(1,0)])
assert gbx.load(convert(ihx))==gbx.load(examples()['hello']);c=CPU(import_file(s,'ihxhello',convert(ihx),117)).boot();assert c.command('ihxhello')=='Hello from GBX!'
for bad in (ihx[:-2]+'00',rec(0,0xcfff,b'\0')+'\n'+rec(1,0),rec(0,0xd000,b'\0'),rec(0,0xd000,b'\0')+'\n'+rec(0,0xd000,b'\1')+'\n'+rec(1,0)):
 try:convert(bad)
 except ValueError:pass
 else:raise AssertionError(bad)
print('PASS: literal printf/sprintf/snprintf, signed/unsigned/hex formatting, truncation and zero-size buffer, exact return counts, unsupported formats rejected; stream access modes and clearerr; Intel HEX adapter round-trip and malformed image rejection.')
