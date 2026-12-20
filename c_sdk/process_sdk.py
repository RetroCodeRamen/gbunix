"""Pack two independently linked task images into a cooperative GBX group."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from c_sdk.app_sdk import pack_banked
from c_sdk import gbx
from pathlib import Path
import argparse
def pack_group(root,peer):
    if not 1<=len(root)<=4096 or not 1<=len(peer)<=4096:raise ValueError('Each task must fit one bank')
    # A cooperative group is fixed: both tasks run at D000 in banks 1 and 2.
    code=root.ljust(4096,b'\0')+peer
    return gbx.pack(code,4096,kind=2,extra_banks=1,reloc=False)
def pack_leader(image):
    unpack(image)
    return gbx.set_kind(image,3)
def unpack(image):
    """D000-linked memory of a single-bank image (relocations applied for D000)."""
    img=gbx.parse(image)
    if img.extra_banks or img.kind not in (0,1):raise ValueError('Expected single-bank GBX')
    return gbx.load(image)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('peer',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.write_bytes(pack_group(unpack(a.root.read_bytes()),unpack(a.peer.read_bytes())))
