#!/usr/bin/env python3
"""Build a disposable, auto-running hardware test ROM without altering normal releases."""
import argparse, pathlib, shutil, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--sdcc',default='sdcc')
 p.add_argument('--output',type=pathlib.Path,default=ROOT/'gbunix-hwtest.gbc')
 a=p.parse_args();sdcc=shutil.which(a.sdcc)
 if not sdcc:raise SystemExit('SDCC not found')
 with tempfile.TemporaryDirectory() as td:
  d=pathlib.Path(td)/'repo'
  shutil.copytree(ROOT,d,ignore=shutil.ignore_patterns('.git','__pycache__','*.gbc','*.sav','*.ram'))
  b=d/'build.py';s=b.read_text()
  start=s.index("get(0xa000); cp(0x47);");end=s.index("\nlabel('initfs')",start)
  s=s[:start]+"jp('initfs') # Diagnostic ROM intentionally resets metadata on every boot."+s[end:]
  s=s.replace("call('boot_success')","call('boot_success'); copy('diagnostic_cmd',CMD); call('execute')",1)
  s=s.replace("label('main'); call('bg_tick')","string('diagnostic_cmd','hwtest'); label('main'); call('bg_tick')",1)
  b.write_text(s)
  def run(*args):subprocess.run([sys.executable,*args],cwd=d,check=True,env=dict(__import__('os').environ,PYTHONPATH=str(d)))
  def app(name):
   run('c_sdk/sdcc_build.py','c_sdk/sdcc/'+name+'.c','apps/'+name,'--sdcc',sdcc)
   if name=='hwtest':
    f=d/'apps/hwtest';r=bytearray(f.read_bytes());r[7]=3;f.write_bytes(r)
  header=d/'c_sdk/sdcc/diag_edges.h'
  header.write_text('#define DIAG_BANKS 16\nstatic const unsigned char diag_edge[15][8]={{0}};\n')
  for name in ('diagdisk','diagpeer','hwtest'):app(name)
  def image():
   run('build.py');return (d/'gbunix-0.6.5.gbc').read_bytes()
  def edges(r):
   n=len(r)//16384
   return '#define DIAG_BANKS %d\nstatic const unsigned char diag_edge[%d][8]={\n'%(n,n-1)+''.join('{'+','.join(str(b) for b in r[i*16384+16380:i*16384+16388])+'},\n' for i in range(n-1))+'};\n'
  for _ in range(5):
   r=image();h=edges(r)
   if header.read_text()==h:break
   header.write_text(h);app('hwtest')
  else:raise RuntimeError('ROM edge expectations did not converge')
  a.output.write_bytes(r)
  print(a.output,len(r),'bytes')
if __name__=='__main__':main()
