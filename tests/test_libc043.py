from pathlib import Path
from tempfile import TemporaryDirectory
from tests.test import CPU
from tools.save_tool import import_file
from c_sdk.cc import compile_file
src=r'''#include <stdio.h>
#include <string.h>
#include <ctype.h>
int main(void) {
 char b[8]; char *s="ababa";
 if(strncmp(s,"abx",2) || !strncmp(s,"abx",3)) return 1;
 strncpy(b,"hi",6); if(b[2] || b[5] || strcmp(b,"hi")) return 2;
 strncpy(b,"abcde",5); b[5]=0;
 memmove(b+1,b,4); if(strcmp(b,"aabcd")) return 3;
 memmove(b,b+1,4); b[4]=0; if(strcmp(b,"abcd")) return 4;
 if(strrchr(s,'a')!=s+4 || strrchr(s,0)!=s+5 || strrchr(s,'z')) return 5;
 if(!isdigit('4') || isdigit('a') || !isalpha('Z') || isalpha('0')) return 6;
 if(toupper('a')!='A' || tolower('Z')!='z' || toupper(255)!=255 || tolower(-1)!=-1) return 7;
 puts("libc OK"); return 0;
}'''
with TemporaryDirectory() as td:
 p=Path(td)/'libctest.c';p.write_text(src);data=compile_file(p)
 c=CPU(import_file(CPU().boot().sram,'libctest',data,117)).boot();assert c.command('libctest')=='libc OK',c.text()
print('PASS: 8 libc helpers; bounded copy, overlap in both directions, character boundaries, null search')
