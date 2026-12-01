"""Plain Python (no UE), 2026-11-28: the slash storm sword mark (FB_Arthur_P{1,2}_GridActiveWorldOne) was never drawn in PIE.
Cause: sprites that crop a region of the 128x64 texture (source_uv 32,0 / 32x64) render empty, while full-texture sprites render
(swap test, Saved/BossSoak/slash13). Write the crop (manifest world_runtime_crop_px) as its own 32x64 PNG per frame into
ArtSource/.../WorldPlane/RuntimeCut (ArtSource stays out of Git); import_grid_active_cut.py imports them as full-texture sprites.
"""
import json
import struct
import zlib
from pathlib import Path

P = Path(__file__).resolve().parents[2]


def load(f):
    d = f.read_bytes()
    p, idat = 8, b''
    while p < len(d):
        n, = struct.unpack('>I', d[p:p + 4])
        t, c = d[p + 4:p + 8], d[p + 8:p + 8 + n]
        p += 12 + n
        if t == b'IHDR':
            w, h, bd, ct = struct.unpack('>IIBB', c[:10])
        if t == b'IDAT':
            idat += c
    assert ct == 6 and bd == 8, (f, ct, bd)
    raw, st, rows, prev, i = zlib.decompress(idat), w * 4, [], bytearray(w * 4), 0
    for _ in range(h):
        ft = raw[i]
        r = bytearray(raw[i + 1:i + 1 + st])
        i += 1 + st
        for x in range(st):
            a = r[x - 4] if x >= 4 else 0
            b = prev[x]
            c = prev[x - 4] if x >= 4 else 0
            if ft == 1:
                r[x] = (r[x] + a) & 255
            elif ft == 2:
                r[x] = (r[x] + b) & 255
            elif ft == 3:
                r[x] = (r[x] + (a + b) // 2) & 255
            elif ft == 4:
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                r[x] = (r[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(r)
        prev = r
    return w, h, rows


def save(f, w, h, rows):
    def chunk(t, c):
        return struct.pack('>I', len(c)) + t + c + struct.pack('>I', zlib.crc32(t + c) & 0xffffffff)
    raw = b''.join(b'\x00' + bytes(r) for r in rows)
    f.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                  + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


for ph in ('1', '2'):
    d = P / f'ArtSource/Characters/Enemies/Final/Arthur/Phase{ph}/Effects/SlashGrid/Active/WorldPlane'
    cx, cy, cw, chh = json.loads((d / 'Asset_Manifest.json').read_text(encoding='utf-8')).get('world_runtime_crop_px', [32, 0, 32, 64])
    out = d / 'RuntimeCut'
    out.mkdir(exist_ok=True)
    n = 0
    for f in sorted(d.glob(f'Arthur_P{ph}_GridActiveWorld_[0-9][0-9].png')):
        w, h, rows = load(f)
        cut = [r[cx * 4:(cx + cw) * 4] for r in rows[cy:cy + chh]]
        save(out / f.name.replace('GridActiveWorld', 'GridActiveCut'), cw, chh, cut)
        n += 1
    print(f'P{ph}: {n} frames -> {out}')
