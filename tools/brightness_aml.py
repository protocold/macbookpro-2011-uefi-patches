"""Generate AML fragments; existing methods retain their package sizes."""
import struct
from pathlib import Path
from tiano_codec import decompress

def pkg(n):
    if n<64: return bytes([n])
    assert n<4096
    return bytes([0x40|(n&15),n>>4])
def package(op,body):
    n=len(body)+1
    if n>=64: n+=1
    return op+pkg(n)+body
def integer(n):
    if n in (0,1): return bytes([n])
    if n<=255: return bytes([0x0a,n])
    return b'\x0b'+struct.pack('<H',n)
def method(name,flags,body): return package(b'\x14',name+bytes([flags])+body)
def iff(condition,body): return package(b'\xa0',condition+body)
def store(x,y): return b'\x70'+x+y
def calc(op,a,b,target=b'\x00'): return bytes([op])+a+b+target
def divide(a,b,target=b'\x00'): return b'\x78'+a+b+b'\x00'+target

# New global fields: SystemIO, 0x770..0x777, two 32-bit fields, ByteAcc
# ByteAcc is deliberate: classic gMux commits the low bytes before high byte.
region=b'\x5b\x80GBRG\x01'+integer(0x770)+integer(8)
fields=package(b'\x5b\x81',b'GBRG\x01'+b'GBMX\x20GBLV\x20')
maxv=calc(0x7b,b'GBMX',b'\x0c\xff\xff\xff\x00')
cur=calc(0x7b,b'GBLV',b'\x0c\xff\xff\xff\x00')
# Only Windows uses new path; Darwin and other OSes retain original methods.
win=b'\x5c_OSI\x0dWindows 2009\x00'
oldset=iff(b'\x90\x92\x95\x68\x00\x92\x94\x68\x0a\x64',b'\x5c\x2f\x04_SB_PCI0IGPUAINT\x01\x68'+store(b'\x68',b'\x5cBRTL'))
setbody=iff(b'\x92'+win,oldset+b'\xa4\x00')
setbody+=iff(b'\x94\x68\x0a\x64',b'\xa4\x00')
setbody+=iff(b'\x95\x68\x0a\x07',store(integer(7),b'\x68')) # avoid a completely dark screen during testing
setbody+=store(maxv,b'\x60')+iff(b'\x93\x60\x00',b'\xa4\x00')
setbody+=store(divide(calc(0x77,b'\x60',b'\x68'),integer(100)),b'GBLV')+store(b'\x68',b'\x5cBRTL')+b'\xa4\x00'
getbody=iff(b'\x92'+win,b'\xa4\x5cBRTL')+store(maxv,b'\x60')+iff(b'\x93\x60\x00',b'\xa4\x5cBRTL')
getbody+=b'\xa4'+divide(calc(0x72,calc(0x77,cur,integer(100)),divide(b'\x60',integer(2))),b'\x60')
append=region+fields+method(b'GBST',9,setbody)+method(b'GBGT',8,getbody)

def patch(a):
    a=bytearray(a)
    assert a[:4]==b'DSDT' and sum(a)%256==0
    assert a[0x22ec:0x230b]==bytes.fromhex('141e5f42434d01a01790929568009294680a6441494e54016870684252544c')
    assert a[0x230b:0x2317]==bytes.fromhex('140b5f42514300a44252544c')
    assert all(n not in a for n in [b'GBRG',b'GBMX',b'GBLV',b'GBST',b'GBGT'])
    a[0x22f3:0x230b]=b'GBST\x68'+b'\xa3'*19
    a[0x2312:0x2317]=b'\xa4GBGT'
    a.extend(append)
    struct.pack_into('<I',a,4,len(a)); a[9]=0; a[9]=(-sum(a))%256
    assert sum(a)%256==0
    return bytes(a)

if __name__=='__main__':
    d=Path('820-2915_A_combined_CRC_FIXED.bin').read_bytes()
    x=decompress(d[0x2fd910+33:]); p=x.find(b'DSDT'); a=x[p:p+struct.unpack_from('<I',x,p+4)[0]]
    b=patch(a)
    print(len(a),len(b),len(append),append.hex())
