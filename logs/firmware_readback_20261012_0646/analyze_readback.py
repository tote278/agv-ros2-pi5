"""Offline flash evidence only: no serial, ROS, reset or flash operations."""
import argparse
import hashlib
import json
import struct
import zlib
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def partition_table(data):
    table = data[0x8000:0x8C00]
    parts = []
    for pos in range(0, len(table), 32):
        row = table[pos:pos + 32]
        magic = struct.unpack_from('<H', row)[0]
        if magic == 0xEBEB:
            if row[16:] != hashlib.md5(table[:pos]).digest():
                raise ValueError('partition MD5 mismatch')
            return parts
        if magic == 0xFFFF:
            raise ValueError('partition MD5 absent; not verified')
        if magic != 0x50AA:
            raise ValueError('partition magic invalid')
        _, typ, subtype, offset, size, label, flags = struct.unpack('<HBBII16sI', row)
        if size == 0 or offset + size > len(data):
            raise ValueError('partition outside dump')
        if any(offset < p['offset'] + p['size'] and p['offset'] < offset + size for p in parts):
            raise ValueError('overlapping partitions')
        parts.append(dict(type=typ, subtype=subtype, offset=offset, size=size,
                          label=label.split(b'\0')[0].decode('ascii'), flags=flags))
    raise ValueError('partition table unterminated')


def image(data):
    if len(data) < 24 or data[0] != 0xE9 or not 1 <= data[1] <= 16:
        raise ValueError('invalid ESP image header')
    cursor, checksum = 24, 0xEF
    for _ in range(data[1]):
        if cursor + 8 > len(data):
            raise ValueError('truncated segment header')
        _, length = struct.unpack_from('<II', data, cursor)
        cursor += 8
        if cursor + length > len(data):
            raise ValueError('truncated segment')
        for byte in data[cursor:cursor + length]:
            checksum ^= byte
        cursor += length
    end = ((cursor + 1 + 15) // 16) * 16
    if end > len(data) or data[end - 1] != checksum:
        raise ValueError('image checksum mismatch')
    appended = data[23]
    if appended not in (0, 1):
        raise ValueError('unknown image hash flag')
    if appended:
        if len(data) < end + 32 or hashlib.sha256(data[:end]).digest() != data[end:end + 32]:
            raise ValueError('image validation SHA mismatch')
        end += 32
    return data[:end]


def ota_entries(data, partition):
    entries = []
    for idx in range(2):
        offset = partition['offset'] + idx * 4096
        seq, state, crc = struct.unpack_from('<I20xII', data, offset)
        expected = zlib.crc32(struct.pack('<I', seq), 0xFFFFFFFF) & 0xFFFFFFFF
        valid = seq != 0xFFFFFFFF and state not in (3, 4) and crc == expected
        entries.append(dict(index=idx, sequence=seq, state=state, crc=crc,
                            computed_crc=expected, valid=valid))
    return entries


def analyze(first, second, candidate):
    if first != second or len(first) != 0x400000:
        raise ValueError('dump mismatch or wrong verified flash size')
    parts = partition_table(first)
    result = dict(dump_bytes=len(first), dump_sha256=sha(first), identical=True,
                  partitions=parts, applications=[], candidate_sha256=sha(candidate))
    apps = sorted([p for p in parts if p['type'] == 0 and 0x10 <= p['subtype'] <= 0x1F],
                  key=lambda p: p['subtype'])
    for p in [p for p in parts if p['type'] == 0]:
        raw = first[p['offset']:p['offset'] + p['size']]
        entry = dict(label=p['label'], offset=p['offset'], subtype=p['subtype'])
        try:
            app = image(raw)
            entry.update(valid=True, length=len(app), sha256=sha(app),
                         candidate_match=app == candidate)
        except ValueError as err:
            entry.update(valid=False, error=str(err), erased=all(b == 255 for b in raw))
        result['applications'].append(entry)
    ota = next((p for p in parts if p['type'] == 1 and p['subtype'] == 0), None)
    result['selected_image'] = None
    if ota and ota['size'] >= 8192 and apps:
        records = ota_entries(first, ota)
        result['ota_entries'] = records
        valid = [r for r in records if r['valid']]
        if valid:
            selected = max(valid, key=lambda r: (r['sequence'], -r['index']))
            # ESP-IDF bootloader selection. Pending/new remain unverified here.
            slot = ((selected['sequence'] - 1) & 0xFFFFFFFF) % len(apps)
            if [p['subtype'] for p in apps] != list(range(0x10, 0x10 + len(apps))):
                raise ValueError('non-contiguous OTA subtype mapping')
            match = next(a for a in result['applications'] if a['offset'] == apps[slot]['offset'])
            if match['valid'] and selected['state'] in (2, 0xFFFFFFFF):
                result['selected_image'] = match
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.first.read_bytes(), args.second.read_bytes(),
                             args.candidate.read_bytes()), indent=2))
