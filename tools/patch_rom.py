#!/usr/bin/env python3
"""Offline, fail-closed patcher for the validated 2011 MBP firmware volumes."""
import argparse, hashlib, struct, zlib
from pathlib import Path
from tiano_codec import decompress, tiano_compress, optimized_tokens
from brightness_aml import patch

FV, END, HDR = 0x181000, 0x490000, 0x48
ACPI, VBIOS = 0x2fd910, 0x3310b0
BASE_A = 'd3b7797e88dc0b9e63239cd51fbb5bbafad9c5b882f31e219d2ef059ea78a35b'
BASE_V4 = '6cf0029da41d37679f11c62d4216b8e93393f37f8790fdd3b3e5d9f3159b4466'
RESULT_V5 = '68916463d6ebef0a846de9689ac851e8ed34d1dc916c0bf50447c0f8a886f115'
def align(n): return (n+7)&~7
def sha(b): return hashlib.sha256(b).hexdigest()
def sum16(b): return sum(struct.unpack('<'+'H'*(len(b)//2),b))&65535
def verify(d):
    assert len(d)==0x800000 and d[FV+40:FV+44]==b'_FVH'
    assert struct.unpack_from('<H',d,FV+48)[0]==HDR and sum16(d[FV:FV+HDR])==0
    assert struct.unpack_from('<I',d,FV+8)[0]==zlib.crc32(d[FV+HDR:END])
    p=FV+HDR; files={}
    while d[p:p+24]!=b'\xff'*24:
        n=int.from_bytes(d[p+20:p+23],'little'); assert 24<=n<=END-p
        f=d[p:p+n]; assert f[23]==0xf8 and (sum(f[:23])-f[17])%256==0
        assert (sum(f[24:])+f[17])%256==0 if f[19]&0x40 else f[17]==0xaa
        assert d[p+n:align(p+n)]==b'\xff'*(align(p+n)-p-n)
        files[p]=f; p=align(p+n)
    assert d[p:END]==b'\xff'*(END-p) and struct.unpack_from('<I',d,FV+12)[0]==p-FV
    return files,p
def unpack(f):
    assert f[27]==1 and f[32]==1 and int.from_bytes(f[24:27],'little')==len(f)-24
    trace=[]; raw=decompress(f[33:],trace=trace)
    assert len(raw)==struct.unpack_from('<I',f,28)[0] and struct.unpack_from('<I',f,33)[0]==len(f)-41
    return raw,trace
def pack(old,raw,trace):
    cuts=[b[0][0] for b in trace[1:]]
    comp=tiano_compress(raw,provided=optimized_tokens(raw,trace,cuts),cuts=cuts[:]); assert decompress(comp)==raw
    section=(9+len(comp)).to_bytes(3,'little')+b'\x01'+struct.pack('<IB',len(raw),1)+comp
    h=bytearray(old[:24]);h[20:23]=(24+len(section)).to_bytes(3,'little');h[16:18]=b'\0\0';h[16]=(-sum(h[:23]))%256;h[17]=(-sum(section))%256
    f=bytes(h)+section; assert unpack(f)[0]==raw; return f
def pad(n):
    assert n>=24 and n%8==0
    h=bytearray(24);h[17]=0xaa;h[18]=0xf0;h[20:23]=n.to_bytes(3,'little');h[23]=0xf8;h[16]=(-(sum(h[:23])-h[17]))%256
    return bytes(h)+b'\xff'*(n-24)
def replace(base, old, used, replacements):
    out=bytearray(base)
    for addr,f in replacements.items():
        end=align(addr+len(old[addr]));after=end
        if end in old and old[end][18]==0xf0: after=align(end+len(old[end]))
        n=align(addr+len(f)); assert n<=after and (after==n or after-n>=24)
        out[addr:n]=f+b'\xff'*(n-addr-len(f))
        if after>n: out[n:after]=pad(after-n)
    struct.pack_into('<I',out,FV+8,zlib.crc32(out[FV+HDR:END]));out[FV+0x32:FV+0x34]=b'\0\0';struct.pack_into('<H',out,FV+0x32,(-sum16(out[FV:FV+HDR]))&65535)
    new,newused=verify(out);assert newused==used
    assert {p for p,f in old.items() if f[18]!=0xf0}=={p for p,f in new.items() if f[18]!=0xf0}
    assert all(new[p]==old[p] for p in old if p not in replacements and old[p][18]!=0xf0)
    assert out[:FV]==base[:FV] and out[END:]==base[END:]
    return bytes(out)
def patch_image(base):
    if not __debug__: raise RuntimeError('Do not run with Python -O')
    old,used=verify(base); digest=sha(base[FV:END]); assert digest in (BASE_A,BASE_V4), 'Unknown firmware volume; stop.'
    if digest==BASE_A:
        ar,at=unpack(old[ACPI]); p=0x384;n=int.from_bytes(ar[p:p+3],'little'); dsdt=ar[p+4:p+n]; newdsdt=patch(dsdt)
        sec=(len(newdsdt)+4).to_bytes(3,'little')+b'\x19'+newdsdt
        newar=ar[:p]+sec+b'\0'*((-len(sec))%4)+ar[p+((n+3)&~3):]
        raw,trace=unpack(old[VBIOS]);v=bytearray(raw);off=0xad0
        assert v[off:off+18]==b'$VBT SANDYBRIDGE-M' and v[off+0x5aa:off+0x5ac]==b'\xff\x81'
        assert sum(v[32:])%256==0 and zlib.crc32(v[28:])==struct.unpack_from('<I',v,24)[0]
        v[off+0x5aa]=0xf7;v[off+26]=(v[off+26]+8)%256;assert sum(v[32:])%256==0;struct.pack_into('<I',v,24,zlib.crc32(v[28:]))
        base=replace(base,old,used,{ACPI:pack(old[ACPI],newar,at),VBIOS:pack(old[VBIOS],bytes(v),trace)})
        assert sha(base[FV:END])==BASE_V4
        old,used=verify(base)
    raw,trace=unpack(old[VBIOS]);v=bytearray(raw);off=0xad0
    assert v[off:off+18]==b'$VBT SANDYBRIDGE-M' and v[off+0x5aa:off+0x5ac]==b'\xf7\x81'
    assert v[off+0xf15:off+0xf19]==bytes.fromhex('2b610006')
    assert sum(v[32:])%256==0 and zlib.crc32(v[28:])==struct.unpack_from('<I',v,24)[0]
    for i in range(16):
        p=off+0xf19+6*i;assert v[p:p+6]==bytes.fromhex('4ac8000058aa');v[p]=0x48
    v[off+26]=(v[off+26]+32)%256
    assert sum(v[32:])%256==0 and sum(v[off:off+0xf91])%256==sum(raw[off:off+0xf91])%256
    struct.pack_into('<I',v,24,zlib.crc32(v[28:]))
    out=replace(base,old,used,{VBIOS:pack(old[VBIOS],bytes(v),trace)})
    assert sha(out[FV:END])==RESULT_V5
    return out
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('input',type=Path);parser.add_argument('output',type=Path);args=parser.parse_args()
    if args.output.exists(): parser.error('Output already exists; refusing overwrite')
    result=patch_image(args.input.read_bytes());args.output.write_bytes(result)
    print('Verified output SHA256:',sha(result));print('Firmware volume SHA256:',sha(result[FV:END]))
