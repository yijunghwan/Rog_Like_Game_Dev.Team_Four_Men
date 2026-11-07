"""User-approved pixel copying: preserve the atlas and add four 32px inner turns."""
from pathlib import Path
import hashlib
import json
from PIL import Image

P = Path(__file__).resolve().parents[2]
R = P / 'ArtSource/Production/20261107/RoomVariant_Corners_v3'
R.mkdir(parents=True, exist_ok=True)
source = P / 'Content/PixelArt/Tiles/dungeon_tileset_32px.png'
original = Image.open(source).convert('RGBA')
assert original.size == (256, 96)
atlas = Image.new('RGBA', (256, 128))
atlas.paste(original, (0, 0))
records = []
for dx, dy, index in [(1, 1, 24), (-1, 1, 25), (1, -1, 26), (-1, -1, 27)]:
    horizontal, vertical = (4 if dy > 0 else 6), (7 if dx > 0 else 5)
    tile = Image.new('RGBA', (32, 32))
    for y in range(32):
        for x in range(32):
            # Use the farther cap: adjoining wall ends meet at one corner point.
            dh, dv = (y if dy > 0 else 31-y), (x if dx > 0 else 31-x)
            part = vertical if dv > dh else horizontal
            tile.putpixel((x, y), original.getpixel(((part % 8)*32+x, (part // 8)*32+y)))
    atlas.paste(tile, ((index % 8)*32, (index // 8)*32))
    # Away from the junction, each outer edge continues the opposite face.
    for step in range(4, 32):
        x, y = (step if dx > 0 else 31-step), (0 if dy > 0 else 31)
        assert tile.getpixel((x,y)) == original.getpixel(((vertical % 8)*32+x, (vertical // 8)*32+y))
        x, y = (0 if dx > 0 else 31), (step if dy > 0 else 31-step)
        assert tile.getpixel((x,y)) == original.getpixel(((horizontal % 8)*32+x, (horizontal // 8)*32+y))
    records.append(dict(index=index, floor_directions=[dx, dy], sources=[horizontal, vertical]))
assert atlas.crop((0, 0, 256, 96)).tobytes() == original.tobytes()
atlas.save(R / 'DungeonVariants32.png')
occlusion = atlas.copy()
for i in range(4):
    occlusion.paste((0, 0, 0, 0), (i*32, 0, i*32+32, 32))
occlusion.save(R / 'DungeonVariants32_Occlusion.png')
(R / 'manifest.json').write_text(json.dumps(dict(tile_px=32, tile_cm=100,
    original=str(source), original_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    added=records, method='Copy original pixels from straight wall tiles; no scaling, color changes, or original edits'),
    ensure_ascii=False, indent=2), encoding='utf-8')
print('INNER_CORNERS_BUILT', len(records), atlas.size)
