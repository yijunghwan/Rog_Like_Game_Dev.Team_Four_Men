"""Import approved lights/effect frames without changing pixels or the terrain importer."""
from pathlib import Path
import hashlib, json, os, struct, traceback
import unreal as u

P = Path(u.Paths.project_dir())
data = json.loads(Path(os.environ['AR_FACILITY_SPEC']).read_text(encoding='utf-8'))
R = Path(data['root_source'])
O = P / 'Saved' / data['run_name']
DEST = '/Game/Game/Maps/FacilityRooms/' + data['facility'] + '/Modular'
B, E = u.BlueprintEditorLibrary, u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
saved, sources = [], {}

def save(asset):
    assert asset.get_path_name().startswith((DEST+'/', '/Game/Game/Maps/Facilities/'))
    assert E.save_loaded_asset(asset, False), asset.get_path_name()
    saved.append(asset.get_path_name())

def asset(name, cls, factory):
    path = DEST + '/' + name
    result = u.load_asset(path) if E.does_asset_exist(path) else T.create_asset(name, DEST, cls, factory)
    assert isinstance(result, cls), path
    return result

def sprite(name, source):
    source = Path(source)
    sources[str(source)] = hashlib.sha256(source.read_bytes()).hexdigest()
    w, h = struct.unpack('>II', source.read_bytes()[16:24])
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path, task.destination_name = DEST, 'T_' + name
    task.automated, task.replace_existing, task.save = True, True, False
    T.import_asset_tasks([task])
    tex = u.load_asset(DEST + '/T_' + name)
    assert isinstance(tex, u.Texture2D)
    for key, value in [('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                       ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D), ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON), ('srgb', True)]:
        tex.set_editor_property(key, value)
    save(tex)
    result = asset('SPR_' + name, u.PaperSprite, u.PaperSpriteFactory())
    for key, value in [('source_texture', tex), ('source_uv', u.Vector2D()), ('source_dimension', u.Vector2D(w, h)),
                       ('pixels_per_unreal_unit', .32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                       ('default_material', u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')),
                       ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(w/2, h/2))]:
        result.set_editor_property(key, value)
    save(result)
    return result

def components(bp):
    return {str(L.get_variable_name(L.get_data(h))): (h, L.get_object_for_blueprint(L.get_data(h), bp))
            for h in S.k2_gather_subobject_data_for_blueprint(bp)}

def component(bp, name, cls):
    cs = components(bp)
    if name in cs:
        handle = cs[name][0]
    else:
        handle, why = S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=cs['BackSprite'][0], new_class=cls, blueprint_context=bp))
        assert handle, str(why)
        assert S.rename_subobject(handle, u.Text(name))
    assert S.attach_subobject(components(bp)['BackSprite'][0], handle)
    return L.get_object_for_blueprint(L.get_data(handle), bp)

def place(c, px, order):
    nx, ny = data['npc_pixel']
    x, y = px
    c.set_editor_property('relative_location', u.Vector((x-nx)*3.125, 0, (ny-y)*3.125))
    c.set_editor_property('cast_shadow', False)
    c.set_editor_property('can_ever_affect_navigation', False)
    c.set_collision_profile_name('NoCollision')
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_visibility(True, False)
    c.set_translucent_sort_priority(order)
    c.set_material(0, u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'))

try:
    bp = u.load_asset('/Game/Game/Maps/Facilities/BP_' + data['npc_kind'] + 'RoomFacility')
    cdo = u.get_default_object(B.generated_class(bp))
    stable_names = ['Idle', 'PromptFrames', 'PromptHeightPixels', 'ScreenClass', 'UIImages']
    before = {n: str(cdo.get_editor_property(n)) for n in stable_names}
    lights = data.get('lights', [{'sprite': 'Light_WarmPool_2m', 'px': p} for p in data.get('lantern_lights_2m_px', [])])
    cache = {}
    for i, light in enumerate(lights):
        name = light['sprite']
        if name not in cache:
            source = R / light.get('file', 'Native/' + name + '.png')
            cache[name] = sprite(name, source)
        c = component(bp, 'Light_' + str(i), u.PaperSpriteComponent)
        c.set_sprite(cache[name])
        place(c, light['px'], -3500)
    effect_counts = {}
    for name, effect in data.get('effects', {}).items():
        fps = effect.get('fps', {'Firefly': 6, 'CampfireFlame': 8, 'MoonGlow': 4}.get(name))
        assert fps, 'Effect needs explicit fps: ' + name
        frames = [sprite(name + '_f' + str(i), R / source) for i, source in enumerate(effect['sprites'])]
        flipbooks = []
        # Rotated frame sequences retain a distinct starting phase after actor recreation.
        for phase in range(len(frames)):
            fb = asset('FB_' + name + '_Phase' + str(phase), u.PaperFlipbook, u.PaperFlipbookFactory())
            keys = []
            for i in range(len(frames)):
                key = u.PaperFlipbookKeyFrame()
                key.set_editor_property('sprite', frames[(i+phase) % len(frames)])
                key.set_editor_property('frame_run', 1)
                keys.append(key)
            fb.set_editor_property('key_frames', keys)
            fb.set_editor_property('frames_per_second', float(fps))
            fb.set_editor_property('default_material', u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'))
            save(fb)
            flipbooks.append(fb)
        for i, px in enumerate(effect['px']):
            c = component(bp, 'Effect_' + name + '_' + str(i), u.PaperFlipbookComponent)
            c.set_flipbook(flipbooks[i % len(frames)])
            c.set_looping(True)
            c.play_from_start()
            order = 6000 if name == 'Firefly' else next((p['order']+1 for p in data['parts'] if p['name']=='Campfire'), -1800) if name=='CampfireFlame' else -1800
            place(c, px, order)
        effect_counts[name] = len(effect['px'])
    assert B.compile_blueprint(bp)
    assert {n: str(u.get_default_object(B.generated_class(bp)).get_editor_property(n)) for n in stable_names} == before
    save(bp)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in sources.items())
    report = {'success': True, 'saved': saved, 'lights': len(lights), 'effects': effect_counts, 'source_hashes': sources}
except Exception:
    report = {'success': False, 'saved': saved, 'error': traceback.format_exc()}
(O / 'apply_lights.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('FACILITY_LIGHTS_RESULT', report['success'], report.get('error', ''))
u.SystemLibrary.quit_editor()
