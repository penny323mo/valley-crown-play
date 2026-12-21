"""Offline single-full-donor proof: copy unchanged embedded Godot RSCC blocks.
Only diff verified clear byte archives; this does not decode or alter a pack.
"""
import struct
from hashlib import sha256
import compact_delta as codec

def ranges(data):
    yield from codec.files(data)
    for start,length in codec.files(data):
        if length<64 or data[start:start+4]!=b'RSCC' or data[start+length-4:start+length]!=b'RSCC':
            continue
        mode,blk,raw=struct.unpack_from('<III',data,start+4)
        if mode not in range(5) or not 512<=blk<=262144 or not 1<=raw<=100_000_000:continue
        n=raw//blk+1
        if n>8192 or 16+4*n+4>length:continue
        pos=start+16+4*n
        sizes=struct.unpack_from('<'+'I'*n,data,start+16)
        if sum(sizes)+16+4*n+4!=length:continue
        for size in sizes:
            if size>=24:yield pos,size
            pos+=size

def build(old,new):
    if max(len(old),len(new))>64_000_000:raise ValueError('size cap')
    # whole file preference keeps record count low; exact equality before reuse.
    known={}
    for pos,n in ranges(old):known.setdefault((n,sha256(old[pos:pos+n]).digest()),pos)
    chunks=[]
    for pos,n in sorted(ranges(new),key=lambda r:(r[0],-r[1])):
        if chunks and pos<chunks[-1][0]+chunks[-1][2]:continue
        val=new[pos:pos+n]; source=known.get((n,sha256(val).digest()))
        if source is None or val!=old[source:source+n]:continue
        if chunks:
            p,s,z=chunks[-1]
            gap=pos-p-z
            if source-s-z==gap and new[p+z:pos]==old[s+z:source]:
                chunks[-1]=p,s,z+gap+n
                continue
        chunks.append((pos,source,n))
    out=bytearray(b'VCD1'+codec.U32.pack(len(new)))
    p=0
    for pos,src,n in [*chunks,(len(new),0,0)]:
        if pos>p:
            out.extend(codec.OP.pack(codec.LITERAL,pos-p));out.extend(new[p:pos])
        if n:out.extend(codec.OP.pack(src,n))
        p=pos+n
    codec.verify(old,out,new)
    return bytes(out)

def coalesce_runs(old,new,delta):
    """Fill literal gaps with longer exact byte runs from the same donor.
    An anchor only proposes a candidate; compare the entire copied run.
    Bounds keep publisher memory/time independent of hostile repetition.
    """
    step=32
    anchor=16
    minimum=64
    run_limit=65536
    # Use two plausible offsets at most for each repeated anchor.
    hints={}
    for off in range(0,len(old)-anchor+1,step):
        key=old[off:off+anchor]
        if key not in hints:hints[key]=(off,)
        elif len(hints[key])==1:hints[key]+= (off,)
    out=bytearray(delta[:8])
    srcpos=8
    while srcpos<len(delta):
        start,n=codec.OP.unpack_from(delta,srcpos);srcpos+=8
        if start!=codec.LITERAL:
            out.extend(codec.OP.pack(start,n))
            continue
        s=delta[srcpos:srcpos+n];srcpos+=n
        todo=i=0
        while i+minimum<=len(s):
            best=(0,0)
            for off in hints.get(s[i:i+anchor],()):
                mx=min(len(s)-i,len(old)-off,run_limit)
                if mx<minimum or s[i:i+minimum]!=old[off:off+minimum]:continue
                lo,hi=minimum,mx
                while lo<hi:
                    mid=(lo+hi+1)//2
                    if s[i:i+mid]==old[off:off+mid]:lo=mid
                    else:hi=mid-1
                if lo>best[0]:best=lo,off
            length,off=best
            if length:
                # Expand left through still-unwritten literal bytes.
                extra=0
                while i-extra>todo and off>extra and s[i-extra-1]==old[off-extra-1]:extra+=1
                cut=i-extra
                if cut>todo:out.extend(codec.OP.pack(codec.LITERAL,cut-todo));out.extend(s[todo:cut])
                out.extend(codec.OP.pack(off-extra,length+extra))
                todo=i=i+length
            else:i+=1
        if todo<len(s):out.extend(codec.OP.pack(codec.LITERAL,len(s)-todo));out.extend(s[todo:])
    codec.verify(old,out,new)
    return bytes(out) if len(out)<len(delta) else delta

_block_build=build
def build(old,new):
    delta=_block_build(old,new)
    return coalesce_runs(old,new,delta)
