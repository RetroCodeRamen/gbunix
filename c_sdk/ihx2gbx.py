#!/usr/bin/env python3
"""Package externally linked Intel HEX images for GBX/4 (entry at D000)."""
from pathlib import Path
import argparse,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from c_sdk.app_sdk import pack

def parse(text):
    base=0;data={};eof=False;entry=None
    for line_no,line in enumerate(text.splitlines(),1):
        line=line.strip()
        if not line:continue
        if eof or not line.startswith(':'):raise ValueError(f'line {line_no}: invalid record or data after EOF')
        raw=bytes.fromhex(line[1:]);
        if len(raw)<5 or len(raw)!=raw[0]+5 or sum(raw)&255:raise ValueError(f'line {line_no}: length/checksum error')
        n=raw[0]; addr=int.from_bytes(raw[1:3],'big'); kind=raw[3]; payload=raw[4:-1]
        if kind==0:
            for i,v in enumerate(payload):
                a=base+addr+i
                if not 0xd000<=a<0xe000 or a in data:raise ValueError(f'line {line_no}: overlapping or out-of-arena address {a:#x}')
                data[a]=v
        elif kind==1:
            if n or addr:raise ValueError('malformed EOF')
            eof=True
        elif kind in (2,4):
            if n!=2 or addr:raise ValueError('malformed extended address')
            base=int.from_bytes(payload,'big')<<(4 if kind==2 else 16)
        elif kind in (3,5):
            if n!=4 or addr or entry is not None:raise ValueError('malformed or duplicate entry record')
            entry=(int.from_bytes(payload[:2],'big')<<4)+int.from_bytes(payload[2:],'big') if kind==3 else int.from_bytes(payload,'big')
        else:raise ValueError(f'unknown record type {kind}')
    if not eof:raise ValueError('require EOF')
    return data,entry

def convert(text):
    data,entry=parse(text)
    if 0xd000 not in data or (entry is not None and entry!=0xd000):raise ValueError('require executable entry at D000')
    return pack(bytes(data.get(a,0) for a in range(0xd000,max(data)+1)))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    a.output.write_bytes(convert(a.input.read_text()));print(a.output)
if __name__=='__main__':main()
