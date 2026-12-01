#!/usr/bin/env python3
"""Fail-closed offline patcher for *one verified* 2011 MacBook Pro firmware revision.

The XOR delta holds only differences between two firmware volumes, not whole
Apple firmware images. The tool never accesses the SPI hardware or flashes.
"""
import argparse
import hashlib
import struct
import sys
import zlib
from pathlib import Path

FV_START = 0x181000
FV_END = 0x490000
ROM_SIZE = 0x800000
STOCK_FV_SHA256 = "c80b52dec506cde3fbf054315c4eed09f81085d9e159fc9c9eb0fc5f5034d61a"
PATCHED_FV_SHA256 = "68916463d6ebef0a846de9689ac851e8ed34d1dc916c0bf50447c0f8a886f115"
DELTA = Path(__file__).resolve().parents[1] / "patches" / "stock-to-final.xor.zlib"

def digest(b):
    return hashlib.sha256(b).hexdigest()

def apply(stock, blob):
    if len(stock) != ROM_SIZE:
        raise ValueError("Expected an 8 MiB SPI dump")
    if digest(stock[FV_START:FV_END]) != STOCK_FV_SHA256:
        raise ValueError("Unsupported firmware volume / revision; no bytes were changed")
    data = zlib.decompress(blob)
    count, = struct.unpack_from('<I', data)
    index = 4
    result = bytearray(stock)
    previous_end = 0
    for _ in range(count):
        if index + 8 > len(data):
            raise ValueError("Truncated delta header")
        offset, length = struct.unpack_from('<II', data, index)
        index += 8
        if not length or offset < previous_end or offset + length > FV_END - FV_START or index + length > len(data):
            raise ValueError("Invalid delta record")
        pos = FV_START + offset
        for j, value in enumerate(data[index:index + length]):
            result[pos+j] ^= value
        index += length
        previous_end = offset + length
    if index != len(data):
        raise ValueError("Unexpected trailing patch data")
    if digest(result[FV_START:FV_END]) != PATCHED_FV_SHA256:
        raise ValueError("Output failed SHA-256 verification")
    if result[:FV_START] != stock[:FV_START] or result[FV_END:] != stock[FV_END:]:
        raise ValueError("Unexpected change outside targeted firmware volume")
    return bytes(result)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--board',choices=['820-2915','820-2914'],required=True,
                    help='Must match YOUR physical logic board; not inferred from shared firmware volume')
    ap.add_argument('--input',required=True,type=Path)
    ap.add_argument('--output',type=Path,help='Output ROM, omitted for validation-only --dry-run')
    ap.add_argument('--dry-run',action='store_true')
    args=ap.parse_args()
    if not args.dry_run and not args.output:
        ap.error('--output is required unless --dry-run is selected')
    if args.output and args.output.resolve()==args.input.resolve():
        ap.error('Refusing to overwrite the source dump')
    if not args.dry_run and args.output.exists():
        ap.error('Output already exists; refusing overwrite')
    try:
        original=args.input.read_bytes()
        modified=apply(original,DELTA.read_bytes())
    except (OSError,ValueError,zlib.error,struct.error) as exc:
        ap.exit(2,'ERROR: '+str(exc)+'\n')
    print('Board selection:', args.board, '(user-confirmed; not automatically detected)')
    print('Input ROM SHA256: ',digest(original))
    print('Input firmware volume SHA256: ',digest(original[FV_START:FV_END]))
    print('Output firmware volume SHA256:',digest(modified[FV_START:FV_END]))
    print('Output ROM SHA256: ',digest(modified))
    print('Outside firmware volume: preserved byte-for-byte')
    if args.dry_run:
        print('DRY RUN: no output written')
    else:
        args.output.write_bytes(modified)
        if args.output.read_bytes()!=modified:
            ap.exit(2,'ERROR: output readback did not match\n')
        print('Wrote:',args.output)
    print('This is NOT a flash operation. Verify the target hardware and keep recovery backup.')

if __name__ == '__main__':
    main()
