import json
import os
import runpy
import unreal as u
S = 'C:/unreal/Rog_Like_Game_Dev.Team_Four_Men/Scripts/EnemyArt/'
os.environ['FX_SRC'] = 'Ch1/WolfLeader/Effects/Melee'
os.environ['FX_DEST'] = '/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/FX'
os.environ['FX_MAT'] = ''
runpy.run_path(S + 'import_enemy_fx_folder.py', run_name='__main__')
m = json.load(open('C:/unreal/Rog_Like_Game_Dev.Team_Four_Men/ArtSource/Characters/Enemies/Ch1/WolfLeader/Effects/Melee/Bite/Current_Manifest.json', encoding='utf-8'))
dx, dy = 10, -21   # Composite_Recipes: Melee/Bite offset (10,-21) from the body pivot
out = []
for d in ('R', 'L'):
    f = u.load_asset('/Game/Game/Art/Characters/Enemies/Ch1/WolfLeader/FX/FB_WolfLeader_BossBite_' + d)
    base = (m.get('pivot_by_direction') or {}).get(d) or m['pivot']
    x = base[0] + dx if d == 'L' else base[0] - dx
    for k in f.get_editor_property('key_frames'):
        s = k.get_editor_property('sprite')
        s.set_editor_property('custom_pivot_point', u.Vector2D(x, base[1] - dy))
        assert u.EditorAssetLibrary.save_loaded_asset(s, False)
    out.append(f'{d} frames {f.get_num_key_frames()} canvas {m.get("canvas")} pivot {base}')
u.log_warning('[Bite] ' + ' | '.join(out))
