"""Pack two independently linked task images into a cooperative GBX group."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from c_sdk.app_sdk import pack_banked
from pathlib import Path
import argparse
def pack_group(root,peer):
    if not 1<=len(root)<=4096 or not 1<=len(peer)<=4096:raise ValueError('Each task must fit one bank')
    b=bytearray(pack_banked([root,peer]));b[7]=2;return bytes(b)
def pack_leader(image):
    unpack(image)
    b=bytearray(image);b[7]=3;return bytes(b)
def unpack(image):
    if len(image)<9 or image[:4]!=b'GBX\x04' or image[6] or image[7] not in (0,1) or int.from_bytes(image[4:6],'little')!=len(image)-8 or len(image)>4104:raise ValueError('Expected single-bank GBX')
    return image[8:]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('peer',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.write_bytes(pack_group(unpack(a.root.read_bytes()),unpack(a.peer.read_bytes())))
