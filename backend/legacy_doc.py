"""Bounded reader for the main text story of unencrypted binary Word 97–2003 documents.
No Office process, macro evaluation, embedded objects, or external links.
"""
import struct


def _u32(buf,offset):
    return struct.unpack_from("<I",buf,offset)[0]


def _entries(buf):
    return struct.unpack("<%dI" % (len(buf)//4),buf)


def _streams(data):
    if data[:8]!=bytes.fromhex("d0cf11e0a1b11ae1") or data[30] not in (9,12):
        raise ValueError()
    size=1<<data[30]
    count=len(data)//size-1

    def sector(index):
        if not 0<=index<count:
            raise ValueError()
        return data[(index+1)*size:(index+2)*size]

    ids=list(_entries(data[76:512]))
    head=_u32(data,68)
    seen=set()
    while head<0xfffffffa:
        if head in seen or len(ids)>count+size:
            raise ValueError()
        seen.add(head)
        values=_entries(sector(head))
        ids.extend(values[:-1])
        head=values[-1]
    n=_u32(data,44)
    if not 0<n<=count or n>count*4//size+2:
        raise ValueError()
    fat=_entries(b"".join(sector(i) for i in ids[:n]))

    def chain(start,table,read):
        blocks=[]
        visited=set()
        while start<0xfffffffa:
            if start in visited or start>=len(table):
                raise ValueError()
            visited.add(start)
            blocks.append(read(start))
            start=table[start]
        return b"".join(blocks)

    directory=chain(_u32(data,48),fat,sector)
    items={}
    for i in range(0,len(directory),128):
        entry=directory[i:i+128]
        if entry[66] in (2,5):
            key=entry[:62].decode("utf-16-le",errors="replace").split("\0")[0]
            items[key]=(_u32(entry,116),_u32(entry,120))
    if "EncryptedPackage" in items:
        raise PermissionError()
    mini=chain(items["Root Entry"][0],fat,sector)
    table=_entries(chain(_u32(data,60),fat,sector))
    def stream(name):
        index,length=items[name]
        if length<4096:
            raw=chain(index,table,lambda i:mini[64*i:64*(i+1)])
        else:
            raw=chain(index,fat,sector)
        if len(raw)<length:raise ValueError()
        return raw[:length]
    return stream


def read(data):
    stream=_streams(data)
    body=stream("WordDocument")
    if body[:2]!=b"\xec\xa5":raise ValueError()
    flags=struct.unpack_from("<H",body,10)[0]
    if flags & 0x8100:raise PermissionError()
    table=stream("1Table" if flags & 0x200 else "0Table")
    length=_u32(body,76)
    offset,span=struct.unpack_from("<II",body,418)
    clx=table[offset:offset+span]
    pos=0
    while clx[pos]==1:
        pos+=3+struct.unpack_from("<H",clx,pos+1)[0]
    if clx[pos]!=2 or length>1000000:raise ValueError()
    size=_u32(clx,pos+1)
    pieces=clx[pos+5:pos+5+size]
    n=(size-4)//12
    if len(pieces)!=size or not 1<=n<=50000 or size!=4+12*n:raise ValueError()
    out=[]
    for i in range(n):
        start,end=struct.unpack_from("<II",pieces,4*i)
        if start>=length:break
        if end<start:raise ValueError()
        fc=_u32(pieces,4*(n+1)+8*i+2)
        compressed=bool(fc & 0x40000000)
        index=(fc & 0x3fffffff)//(2 if compressed else 1)
        stop=index+(min(end,length)-start)*(1 if compressed else 2)
        if stop>len(body):raise ValueError()
        out.append(body[index:stop].decode("cp1252" if compressed else "utf-16-le",errors="replace"))
    return "".join(out).replace("\r","\n").replace("\x07","\n").replace("\x0b","\n")
