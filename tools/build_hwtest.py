#!/usr/bin/env python3
"""Compile the integrated GB/UNIX self-test applications into the normal ROM archive.

The diagnostics are part of c_sdk/build_sdcc_apps.SDCC_APPS; this entry point
rebuilds only them.
"""
import argparse, pathlib, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from c_sdk.build_sdcc_apps import SDCC_APPS, build_one
HWTEST=('diagdisk','diagpeer','diagfs','diagsram','hwtest','storcheck','tracepool')
def build_apps(compiler):
 for src,dst,argv in SDCC_APPS:
  if dst not in HWTEST:continue
  data=build_one(src,dst,argv,compiler)
  (ROOT/'apps'/dst).write_bytes(data)
  print(dst,len(data),'bytes')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sdcc',default='sdcc');a=p.parse_args();build_apps(a.sdcc)
