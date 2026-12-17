#!/usr/bin/env python3
"""Compile the integrated GB/UNIX self-test applications into the normal ROM archive."""
import argparse, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from c_sdk.sdcc_build import build
from c_sdk.process_sdk import pack_leader
def build_apps(compiler):
 for name in ('diagdisk','diagpeer','diagfs','diagsram','hwtest','storcheck','tracepool'):
  data=build(ROOT/'c_sdk'/'sdcc'/(name+'.c'),compiler)
  if name in ('hwtest','storcheck'):data=pack_leader(data)
  (ROOT/'apps'/name).write_bytes(data)
  print(name,len(data),'bytes')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sdcc',default='sdcc');a=p.parse_args();build_apps(a.sdcc)
