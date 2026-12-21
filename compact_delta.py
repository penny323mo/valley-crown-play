"""Offline proof only. Read exact unencrypted Godot 4.6 PCK v3 pairs."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

U32 = struct.Struct('<I')
OP = struct.Struct('<II')
HEADER = struct.Struct('<4s7I')
LITERAL = 0xffffffff

def digest(b):
    return hashlib.sha256(b).hexdigest()

def files(b):
    magic, version, major, minor, patch, flags, base, base_high = HEADER.unpack_from(b)
    if (magic, version, major, minor, patch, flags, base_high) != (b'GDPC', 3, 4, 6, 3, 2, 0):
        raise ValueError('unsupported PCK header')
    index, = struct.unpack_from('<Q', b, 32)
    if not 104 <= base <= index <= len(b)-4:
        raise ValueError('invalid directory range')
    count, = U32.unpack_from(b, index)
    if not 1 <= count <= 10000:
        raise ValueError('invalid file count')
    p, out, seen = index+4, [], set()
    for _ in range(count):
        n, = U32.unpack_from(b,p); p+=4
        if not 0 < n <= 4096 or n % 4 or p+n+36 > len(b):
            raise ValueError('invalid directory record')
        name=b[p:p+n].rstrip(b'\0')
        off, size, _md5, attrs = struct.unpack_from('<QQ16sI', b, p+n)
        if not name or name in seen or attrs or off+size > index-base:
            raise ValueError(f'invalid entry {name!r}')
        seen.add(name)
        p += n+36
        if size >= 64:
            out.append((base+off,size))
    out.sort()
    if any(a+n>q for (a,n),(q,_) in zip(out,out[1:])):
        raise ValueError('overlapping entries')
    return out

def verify(old, delta, new):
    if delta[:4] != b'VCD1' or U32.unpack_from(delta,4)[0] != len(new):
        raise ValueError('header')
    p, rebuilt = 8, bytearray()
    while p < len(delta):
        off,n = OP.unpack_from(delta,p); p+=8
        src, at = (delta,p) if off==LITERAL else (old,off)
        if not n or n > len(src)-at or n > len(new)-len(rebuilt):
            raise ValueError('invalid span')
        rebuilt.extend(src[at:at+n])
        if off==LITERAL:
            p+=n
    if rebuilt != new:
        raise ValueError('byte reconstruction mismatch')

def build(old,new):
    if max(len(old),len(new))>64_000_000:
        raise ValueError('prototype size limit')
    catalog={}
    for off,n in files(old):
        catalog.setdefault((n,digest(old[off:off+n])),off)
    copies=[]
    for off,n in files(new):
        spot=catalog.get((n,digest(new[off:off+n])))
        if spot is None or new[off:off+n] != old[spot:spot+n]:
            continue
        if copies:
            prev, origin, size = copies[-1]
            gap=off-prev-size
            if spot-origin-size==gap and new[prev+size:off]==old[origin+size:spot]:
                copies[-1]=(prev,origin,size+gap+n)
                continue
        copies.append((off,spot,n))
    out=bytearray(b'VCD1'+U32.pack(len(new)))
    p=0
    for off,spot,n in [*copies,(len(new),0,0)]:
        if off>p:
            out.extend(OP.pack(LITERAL,off-p))
            out.extend(new[p:off])
        if n:
            out.extend(OP.pack(spot,n))
        p=off+n
    verify(old,out,new)
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('donor',type=Path);ap.add_argument('target',type=Path);ap.add_argument('delta',type=Path)
    a=ap.parse_args()
    old,new=a.donor.read_bytes(),a.target.read_bytes()
    delta=build(old,new)
    a.delta.write_bytes(delta)
    print(json.dumps({k:{'bytes':len(v),'sha256':digest(v)} for k,v in zip(('donor','target','delta'),(old,new,delta))},indent=2))
