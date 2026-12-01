"""유물 픽셀 스프라이트 데이터 에셋 DA_RelicPixelSprites를 만든다(재설계 v6 구현 3단계).
원본: ArtSource/Items/Relics/PixelVfx_v6/Sprites/manifest.json(이름·프레임 폭·높이·프레임 수·RGBA base64). ArtSource는 Git 제외라
원본이 없으면 아무것도 바꾸지 않는다. 이미 있으면 내용을 새로 채운다.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>"""
import json
from pathlib import Path

import unreal as u

FOLDER = '/Game/Game/Objects/Items/Relics/Presentation/PixelCanvas'
NAME = 'DA_RelicPixelSprites'
PATH = f'{FOLDER}/{NAME}'
MANIFEST = Path(u.Paths.project_dir()) / 'ArtSource/Items/Relics/PixelVfx_v6/Sprites/manifest.json'

if not MANIFEST.exists():
    u.log_warning(f'[relic sprites] 원본 없음: {MANIFEST}')
else:
    data = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if u.EditorAssetLibrary.does_asset_exist(PATH):
        da = u.load_asset(PATH)
    else:
        u.EditorAssetLibrary.make_directory(FOLDER)
        f = u.DataAssetFactory()
        f.set_editor_property('data_asset_class', u.ARRelicPixelSpriteSet)
        da = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, u.ARRelicPixelSpriteSet, f)
    rows = []
    for name in sorted(data):
        m = data[name]
        r = u.ARRelicPixelSpriteData()
        r.set_editor_property('name', name)
        r.set_editor_property('frame_width', int(m['frameWidth']))
        r.set_editor_property('height', int(m['height']))
        r.set_editor_property('frames', int(m['frames']))
        r.set_editor_property('sheet_width', int(m['width']))
        r.set_editor_property('rgba_base64', m['rgba'])
        rows.append(r)
    da.set_editor_property('sprites', rows)
    u.EditorAssetLibrary.save_asset(PATH, only_if_is_dirty=False)
    u.log(f'[relic sprites] {len(rows)}개 저장: {PATH}')
