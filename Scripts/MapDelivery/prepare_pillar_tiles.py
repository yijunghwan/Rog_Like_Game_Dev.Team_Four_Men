"""Pack approved local source tiles for the existing world XY tilemap axes."""
from pathlib import Path
import json
from PIL import Image

P=Path(__file__).resolve().parents[2]
SOURCE=P/'ArtSource/Production/20261113/SquarePillar_TileFirst_v6'
# v3 (2026-11-26): 2x2 footprint, three repeating body rows keep the 6-tile height of the 3x3 v2 pillar.
DEST=P/'ArtSource/Production/20261113/SquarePillar_Runtime_v3'
FOOTPRINT=(2,2);BODY_ROWS=3

def main():
    DEST.mkdir(exist_ok=True)
    manifest=json.loads((SOURCE/'manifest.json').read_text(encoding='utf-8'))
    # Reuse the approved local-tile author; stop before its file-writing pass.
    code=(SOURCE/'build_tiles.py').read_text(encoding='utf-8').split('# All source PNGs exist')[0]
    ns={'__file__':str(SOURCE/'build_tiles.py')}
    exec(compile(code,str(SOURCE/'build_tiles.py'),'exec'),ns)
    ns['hashes'].update({r['pixel_sha256']:name for name,r in manifest['tiles'].items()})
    # The body rows keep the cap clear of the north wall at the same height as before.
    grid,rects,_=ns['tile_plan'](*FOOTPRINT,BODY_ROWS)
    names=list(manifest['tiles']);sheet=Image.new('RGBA',(256,96))
    for i,name in enumerate(names):
        tile=Image.open(SOURCE/manifest['tiles'][name]['file']).convert('RGBA')
        sheet.paste(tile.transpose(Image.Transpose.ROTATE_270),((i%8)*32,(i//8)*32))
    sheet.save(DEST/'Pillar_Tiles_WorldXY.png')
    world_grid=[[names.index(grid[len(grid)-1-x][y]) for x in range(len(grid))] for y in range(len(grid[0]))]
    (DEST/'layout.json').write_text(json.dumps(dict(grid=world_grid,screen_grid=grid,rectangles=rects,
        size_screen=rects['frame'],tile_px=32,pixels_per_metre=32,footprint=list(FOOTPRINT),body_rows=BODY_ROWS,
        source_version=SOURCE.name,source_tiles=names),indent=2),encoding='utf-8')
    print('Runtime pillar atlas',sheet.size,'world grid',len(world_grid[0]),len(world_grid))

if __name__=='__main__':main()
