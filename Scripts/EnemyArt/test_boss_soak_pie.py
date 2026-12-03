"""Boss soak test in PIE (2026-11-25, user '너가 한번 엔진 켜서 각 보스 돌려보고 문제 없는지 체크', '돌릴 때 연출이 이상한 부분도 찾아서').
Run in the full editor (not a commandlet):
  UnrealEditor-Cmd.exe <uproject> -ExecutePythonScript=<this> -NullRHI|-windowed ... (see run line in the work log)
Map: /Game/Game/Tests/Maps/L_BossCrossTest (four boss rooms around the start room). Nothing is saved; the runtime player only
gets damage disabled. For every boss room: enter, let the boss fight for SOAK seconds and record the attack ids it starts
(CurrentAttackIndex), Arthur: then damage it to 45 % (phase 2), wait for the transform and SOAK2 more seconds; the core: its
waves keep running (spawned enemies are not killed for the first half). Then everything is killed and the next room follows.
Env SHOTS=1 -> high-res screenshots every SHOT_EVERY seconds into Saved/BossSoak/<time>/shots (render runs only).
Report: Saved/BossSoak/<time>/report.json (+ Blueprint errors are read from the engine log afterwards).
"""
from pathlib import Path
import json
import os
import time
import traceback
import unreal as u

STAMP = os.environ.get('SOAK_STAMP', time.strftime('%Y%m%d_%H%M%S'))
OUT = Path(u.Paths.project_dir()).resolve() / 'Saved/BossSoak' / STAMP
(OUT / 'shots').mkdir(parents=True, exist_ok=True)
MAP = '/Game/Game/Tests/Maps/L_BossCrossTest'
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
SOAK = float(os.environ.get('SOAK', '40'))
SOAK2 = float(os.environ.get('SOAK2', '35'))
SHOTS = os.environ.get('SHOTS') == '1'
SHOT_EVERY = float(os.environ.get('SHOT_EVERY', '2.5'))
ONLY = [x for x in os.environ.get('SOAK_ONLY', '').split(',') if x]
PROJ = os.environ.get('PROJ_CHECK') == '1'   # measure projectile picture direction vs flight direction
state = dict(phase='waiting', busy=False, log=[], visits=[], shot=0, last_shot=0., proj={}, last_proj=0.)


def rain_check():
    cls = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurRainSword.BP_ArthurRainSword_C')
    lead = foll = 0
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], cls):
        if 'rain_extra' not in state['proj'] and a.get_editor_property('Sprite').get_flipbook():
            fbs = [c.get_flipbook().get_name() if c.get_flipbook() else None for c in a.get_components_by_class(u.PaperFlipbookComponent)]
            if sum(1 for f in fbs if f and 'Embedded' in f) >= 6:
                state['proj']['rain_extra'] = {'n': 1, 'yaw_err': fbs, 'normal_z': [], 'fwd_z': []}
        if a.get_editor_property('Leader'):
            foll += 1
        else:
            lead += 1
    locs = [a.get_actor_location() for a in u.GameplayStatics.get_all_actors_of_class(state['world'], cls)
            if not a.get_health_component().is_dead()]
    if len(locs) > 1:
        md = min((locs[i] - locs[j]).length() for i in range(len(locs)) for j in range(i + 1, len(locs)))
        rr = state['proj'].setdefault('RAIN count/min_dist', {'n': 0, 'yaw_err': [], 'normal_z': [], 'fwd_z': []})
        rr['n'] += 1
        if rr['n'] % 8 == 0 and len(rr['yaw_err']) < 20:
            rr['yaw_err'].append(f'{len(locs)}/{md:.0f}')
    r = state['proj'].setdefault('RAIN leaders/followers', {'n': 0, 'yaw_err': [], 'normal_z': [], 'fwd_z': []})
    r['n'] += 1
    if lead + foll and len(r['yaw_err']) < 12:
        r['yaw_err'].append(f'{lead}/{foll}')


def tornado_check():
    tc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_Tornado.BP_Tornado_C')
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], tc):
        vis = a.get_editor_property('VisActor')
        r = state['proj'].setdefault('TORNADO radius/up_z/dist', {'n': 0, 'yaw_err': [], 'normal_z': [], 'fwd_z': []})
        r['n'] += 1
        if vis and len(r['yaw_err']) < 16:
            fb = vis.get_components_by_class(u.PaperFlipbookComponent)
            up = fb[0].get_up_vector() if fb else None
            d = (state['player'].get_actor_location() - a.get_actor_location()).length()
            tag = 'IN ' if state.get('tp') == a.get_name() else ''
            r['yaw_err'].append(tag + (f"{a.get_editor_property('Radius'):.0f}/{up.z:.2f}/{d:.0f}" if up else 'noFB'))
            if fb and not tag and os.environ.get('TORNADO_TP') == '1':   # next sample: player inside the drawn body
                s = fb[0].get_world_scale().x
                pl = state['player'].get_actor_location()
                c = fb[0].get_world_location() + up * (100.0 * s)
                state['player'].set_actor_location(u.Vector(c.x, c.y, pl.z), False, True)
                state['tp'] = a.get_name()
            else:
                state['tp'] = None
            break


def beam_check():
    bc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurBeam.BP_ArthurBeam_C')
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], bc):
        r = state['proj'].setdefault('BEAM fb/vis/scale/hidden', {'n': 0, 'yaw_err': [], 'normal_z': [], 'fwd_z': []})
        r['n'] += 1
        v = a.get_editor_property('BeamVis')
        fb = v.get_flipbook()
        if SHOTS and fb:   # separate budgets: warning lines / active sword marks
            kind = 'active' if 'One' in fb.get_name() else 'warn'
            if state.get('bs_' + kind, 0) < 4 and time.monotonic() - state.get('bl_' + kind, 0) > 0.2:
                state['bs_' + kind] = state.get('bs_' + kind, 0) + 1
                state['bl_' + kind] = time.monotonic()
                shot('slash_' + kind)
        if len(r['yaw_err']) < 30:
            sc = v.get_world_scale()
            wl, wr = v.get_world_location(), v.get_world_rotation()
            al = a.get_actor_location()
            r['yaw_err'].append(f"loc({wl.x:.0f},{wl.y:.0f},{wl.z:.0f}) actor({al.x:.0f},{al.y:.0f},{al.z:.0f}) rot({wr.pitch:.0f},{wr.yaw:.0f},{wr.roll:.0f}) up{v.get_up_vector().z:.2f} n{v.get_right_vector().z:.2f}")
            r['yaw_err'].append(f"{fb.get_name() if fb else None}/{v.is_visible()}/({sc.x:.1f},{sc.y:.1f},{sc.z:.1f})/{a.get_editor_property('bHidden')}/{a.get_editor_property('Elapsed'):.2f}"
                                f"/pos{v.get_playback_position():.2f}/frame{v.get_playback_position_in_frames()}/{v.get_flipbook_length_in_frames()}/play{v.is_playing()}/loop{v.is_looping()}"
                                f"/rate{v.get_play_rate():.2f}")
        break


def sword_check():
    """2026-11-28: which sword pictures Arthur's summoned / rain swords really show (design mix)."""
    agg = state.setdefault('swords', {})
    for cname, comps in (('BP_ArthurSword', ('SwordVis',)), ('BP_ArthurRainSword', ('Sprite', 'Extra1', 'Extra2', 'Extra3', 'Extra4', 'Extra5'))):
        c = state.setdefault('sc_' + cname, u.load_class(None, f'/Game/Game/Objects/Characters/Enemies/Blueprints/Final/{cname}.{cname}_C'))
        if not c:
            continue
        for a in u.GameplayStatics.get_all_actors_of_class(state['world'], c):
            for cn in comps:
                try:
                    fb = a.get_editor_property(cn).get_flipbook()
                except Exception:
                    continue
                k = f"{cname}.{cn}: {fb.get_name() if fb else None}"
                agg[k] = agg.get(k, 0) + 1


ANIM = os.environ.get('ANIM_AUDIT') == '1'   # 2026-11-28 animation audit: every frame, body flipbooks + owned spawns
STILL = ('Idle', 'Death', 'Groggy', 'Inactive', 'Dead')


def _fbinfo(fb):
    """cached (fps, frame start times, length) of a flipbook"""
    c = state.setdefault('fbc', {})
    k = fb.get_path_name()
    if k not in c:
        fps = fb.get_editor_property('frames_per_second') or 1
        starts, acc = [], 0
        for kf in fb.get_editor_property('key_frames'):
            starts.append(acc / fps)
            acc += kf.get_editor_property('frame_run')
        c[k] = (fps, starts, acc / fps)
    return c[k]


def _aid(a):
    try:
        idx = a.get_editor_property('CurrentAttackIndex')
        if idx is None or idx < 0:
            return ''
        ck = (a.get_class().get_name(), idx)
        ids = state.setdefault('aidc', {})
        if ck not in ids:
            import re
            m = re.search(r'AttackId_[^=]*="?([^",)]+)', a.get_editor_property('Attacks')[idx].export_text())
            ids[ck] = m.group(1) if m else str(idx)
        return ids[ck]
    except Exception:
        return '?'


def anim_audit():
    w = state['world']
    now = u.GameplayStatics.get_time_seconds(w)
    ec = state.setdefault('ebase', u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.BP_EnemyBase_C'))
    au = state.setdefault('anim', {'seg': [], 'cut': [], 'restart': [], 'hold': [], 'n_frames': 0})
    au['n_frames'] += 1
    if au['n_frames'] % 300 == 1:
        allc = u.GameplayStatics.get_all_actors_of_class(w, ec) if ec else []
        au.setdefault('dbg', []).append(f"ec={bool(ec)} n={len(allc)} " + (str([type(x).__name__ for x in allc[:3]]) if allc else ''))
    prev = state.setdefault('aprev', {})
    enemies = {}
    for a in u.GameplayStatics.get_all_actors_of_class(w, ec):
        try:
            sp = a.get_editor_property('Sprite')
            fb = sp.get_flipbook()
        except Exception as ex:
            au.setdefault('dbg', []).append('sprite err ' + str(ex)[:120]) if len(au.get('dbg', [])) < 20 else None
            continue
        nm = a.get_name()
        enemies[nm] = a
        cls = a.get_class().get_name().replace('_C', '')
        fbn = fb.get_name() if fb else 'None'
        pos = sp.get_playback_position()
        ln = sp.get_flipbook_length()
        loop = sp.is_looping()
        p = prev.get(nm)
        if p is None or p['fb'] != fbn:
            if p is not None:
                seg = p['seg']
                seg['dur'] = round(now - seg['t0'], 3)
                rem = p['len'] - p['pos']
                if not p['loop'] and rem > max(0.08, 0.15 * p['len']) and not any(s in p['fb'] for s in STILL):
                    au['cut'].append([cls, p['fb'], fbn, round(p['pos'], 3), round(p['len'], 3), seg['aid']])
                if p.get('hold', 0) > 0.3 and not any(s in p['fb'] for s in STILL):
                    au['hold'].append([cls, p['fb'], round(p['hold'], 3), round(p['len'], 3), seg['aid']])
            seg = {'cls': cls, 'fb': fbn, 'aid': _aid(a), 't0': round(now, 3), 'len': round(ln, 3), 'loop': loop,
                   'rate': round(sp.get_play_rate(), 3), 'lock': 0, 'sp': []}
            try:
                seg['lock'] = round(a.get_editor_property('AnimLockUntil') - now, 3)
            except Exception:
                pass
            if fb and not any(s in fbn for s in ('Idle', 'Move', 'Run')) and len(au['seg']) < 6000:
                au['seg'].append(seg)
                fi = au.setdefault('fbinfo', {})
                if fbn not in fi:   # sprite name + start second of every key (retimed flipbooks are not proportional)
                    fps = fb.get_editor_property('frames_per_second') or 1
                    acc, rows = 0, []
                    for kf in fb.get_editor_property('key_frames'):
                        s_ = kf.get_editor_property('sprite')
                        rows.append([s_.get_name() if s_ else '', round(acc / fps, 3)])
                        acc += kf.get_editor_property('frame_run')
                    fi[fbn] = rows
            prev[nm] = {'fb': fbn, 'pos': pos, 'len': ln, 'loop': loop, 'seg': seg, 'hold': 0, 'a': a}
            continue
        if not loop and pos < p['pos'] - 0.05 and p['pos'] < p['len'] - 0.08:
            au['restart'].append([cls, fbn, round(p['pos'], 3), round(pos, 3), round(p['len'], 3)])
        if not loop and (pos >= ln - 0.02 or not sp.is_playing()):
            p['hold'] = p.get('hold', 0) + (now - p.get('t', now))
        p.update(pos=pos, len=ln, loop=loop, t=now)
    for nm in [k for k in prev if k not in enemies]:
        prev.pop(nm)
    # owned spawns -> attach to the owner's current segment (time from segment start + body flipbook position)
    acts = u.GameplayStatics.get_all_actors_of_class(w, u.Actor)
    if 'aseen' not in state:   # first frame: everything already there is not a spawn
        state['aseen'] = {x.get_name() for x in acts}
        return
    seen = state['aseen']
    cur = set()
    for x in acts:
        xn = x.get_name()
        cur.add(xn)
        if xn in seen or xn in enemies:
            continue
        cn = x.get_class().get_name()
        if not any(k in cn for k in ('Projectile', 'FX', 'Telegraph', 'Hitbox', 'Blast', 'Zone', 'Sword', 'Beam', 'Tornado', 'Wave', 'Bullet', 'Totem', 'Lob', 'Slash', 'Spike', 'Fire', 'Orb')):
            continue
        own = None
        for getter in ('get_owner', 'get_instigator'):
            try:
                o = getattr(x, getter)()
                if o and o.get_name() in prev:
                    own = o.get_name()
                    break
            except Exception:
                pass
        if not own:
            xl = x.get_actor_location()
            best = 400.0
            for nm, pp in prev.items():
                try:
                    d = (pp['a'].get_actor_location() - xl).length()
                except Exception:
                    continue
                if d < best and not any(s in pp['fb'] for s in ('Idle', 'Move', 'Run')):
                    best, own = d, nm
        if own:
            pp = prev[own]
            vis = ''
            for c in x.get_components_by_class(u.PaperFlipbookComponent):
                f = c.get_flipbook()
                if f:
                    vis = f.get_name()
                    break
            if len(pp['seg']['sp']) < 30:
                pp['seg']['sp'].append([round(now - pp['seg']['t0'], 3), cn.replace('_C', ''), vis, round(pp['pos'], 3)])
    seen.clear()
    seen.update(cur)


def fx_check():
    """Every live BP_EnemyLoopFX / telegraph: per flipbook name the longest age seen, its world scale and height."""
    fc = state.setdefault('fxc', u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyLoopFX.BP_EnemyLoopFX_C'))
    tc = state.setdefault('tc', u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossTelegraph.BP_BossTelegraph_C'))
    agg = state.setdefault('fx', {})
    acts = [a for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.Actor)
            if any(k in a.get_class().get_name() for k in ('FX', 'Telegraph', 'Beam', 'Zone', 'Tornado', 'Blast'))]
    for cls in (fc,):
        for a in acts:
            if a.get_editor_property('bHidden'):
                continue
            for c in a.get_components_by_class(u.PaperFlipbookComponent):
                fb = c.get_flipbook()
                if not fb or not c.is_visible():
                    continue
                k = fb.get_name() + ' @' + a.get_class().get_name().replace('_C', '')
                s = c.get_world_scale()
                r = agg.setdefault(k, {'max_age': 0.0, 'scale': '', 'z': 0, 'n': 0})
                age = a.get_game_time_since_creation()
                r['n'] += 1
                if age > r['max_age']:
                    r['max_age'] = round(age, 2)
                    r['scale'] = f'{s.x:.2f},{s.z:.2f}'
                    r['z'] = round(c.get_world_location().z, 1)
            if 'Telegraph' in a.get_class().get_name():
                r = agg.setdefault('TELEGRAPH ' + a.get_class().get_name(), {'max_age': 0.0, 'scale': '', 'z': 0, 'n': 0})
                r['n'] += 1
                r['max_age'] = max(r['max_age'], round(a.get_game_time_since_creation(), 2))


def z_check():
    agg = state.setdefault('enemy_z', {})
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy):
        z = a.get_actor_location().z
        k = a.get_class().get_name()
        r = agg.setdefault(k, {'min': 1e9, 'max': -1e9, 'n': 0, 'below': 0, 'move': ''})
        r['min'] = round(min(r['min'], z), 1)
        r['max'] = round(max(r['max'], z), 1)
        r['n'] += 1
        if z < -50:
            r['below'] += 1
            cm = a.get_movement_component()
            r['move'] = str(cm.get_editor_property('movement_mode')).split('.')[-1] if cm else ''


def zone_shot():
    if not SHOTS or state.get('zone_shots', 0) >= 3:
        return
    bc = state.setdefault('cbc', u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_CoreBlast.BP_CoreBlast_C'))
    vis = [a for a in u.GameplayStatics.get_all_actors_of_class(state['world'], bc) if not a.get_editor_property('bHidden')]
    if len(vis) >= 20 and time.monotonic() - state.get('zone_last', 0) > 1.5:
        state['zone_shots'] = state.get('zone_shots', 0) + 1
        state['zone_last'] = time.monotonic()
        shot('zone')


def proj_check():
    """Every flying actor with a ProjectileMovement: each visible Paper2D component's image right (forward vector) against the
    flight direction (yaw error, degrees) and the image normal (right vector) against world up (flat on the floor = 1)."""
    import math
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.Actor):
        pm = a.get_component_by_class(u.ProjectileMovementComponent)
        if not pm:
            continue
        v = pm.get_editor_property('velocity')
        if v.length() < 50:
            continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if c.get_editor_property('static_mesh') and c.is_visible() and not c.get_editor_property('hidden_in_game'):
                state['proj'].setdefault('MESH ' + a.get_class().get_name() + '.' + c.get_name(), {'n': 0, 'yaw_err': [], 'normal_z': [], 'fwd_z': []})['n'] += 1
        for c in a.get_components_by_class(u.PrimitiveComponent):
            if not isinstance(c, (u.PaperSpriteComponent, u.PaperFlipbookComponent)) or not c.is_visible():
                continue
            if isinstance(c, u.PaperFlipbookComponent) and not c.get_flipbook():
                continue
            if isinstance(c, u.PaperSpriteComponent) and not c.get_editor_property('source_sprite'):
                continue
            f, n = c.get_forward_vector(), c.get_right_vector()
            err = math.degrees(math.atan2(f.y, f.x) - math.atan2(v.y, v.x))
            err = (err + 180) % 360 - 180
            key = a.get_class().get_name() + '.' + c.get_name()
            r = state['proj'].setdefault(key, {'n': 0, 'yaw_err': [], 'normal_z': [], 'fwd_z': []})
            r['n'] += 1
            if r['n'] <= 12:
                r['yaw_err'].append(round(err, 1))
                r['normal_z'].append(round(n.z, 2))
                r['fwd_z'].append(round(f.z, 2))


def note(msg):
    state['log'].append(f'{time.monotonic() - state["t0"]:.1f}s {msg}')


def runtime():
    return state['runtime']


def coord(p):
    return p.x, p.y


def wait(sec):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        yield .05


def settled():
    for _ in range(200):
        if not runtime().is_busy():
            return
        yield .05
    raise RuntimeError('map request did not settle')


def move(target):
    state['cur_room'] = 'ENTER ' + str(target)
    cur = coord(runtime().get_context().room_key.coord)
    d = target[0] - cur[0], target[1] - cur[1]
    di = [(0, 1), (0, -1), (-1, 0), (1, 0)].index(d)
    for _ in range(100):   # 2026-12-01 (0.9.0): the start room can still be busy (opening) for a few seconds
        res = runtime().request_adjacent_room(runtime().get_context().room_instance_id, di)
        if res.accepted or str(res.get_editor_property('failure').get_editor_property('code')) != 'Busy':
            break
        yield .2
    assert res.accepted, 'room request ' + str(target) + ' ' + str(res)
    yield from settled()
    yield .1


def damage(target, amount):
    rq = u.ARCombatDamageRequest()
    for k, v in {'Attacker': state['player'], 'Target': target, 'BaseDamage': amount, 'bGuaranteedHit': True,
                 'bApplyEvasion': False, 'bIgnoreDefense': True, 'bIgnoreShield': True, 'bCanCrit': False,
                 'bApplyOnHitEffects': False, 'bApplyGroggyDamage': False, 'bApplyAmplification': False}.items():
        rq.set_editor_property(k, v)
    u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], rq)


def shot(tag):
    if not SHOTS:
        return
    state['shot'] += 1
    name = str(OUT / 'shots' / f'{state["shot"]:03d}_{tag}.png')
    u.AutomationLibrary.take_high_res_screenshot(1280, 720, name)



HB = os.environ.get('HB_AUDIT') == '1'   # 2026-12-01: hit area vs drawn effect size, per mob
HB_CLS = ('BP_EnemyHitbox', 'BP_EnemyFX', 'BP_EnemyLoopFX', 'BP_EnemyTelegraph', 'BP_WolfSlash', 'BP_GroundZone', 'BP_LingerBlast', 'BP_EnemyProjectile', 'BP_ShamanFireball', 'BP_ShamanWaterOrb', 'BP_EnemyLobShot', 'BP_Tornado', 'BP_WaterBounceBall')


def hb_audit(mob, ident):
    seen = state.setdefault('hb_seen', set())
    rec = state.setdefault('hb', {}).setdefault(ident, [])
    t0 = state.setdefault('hb_t0', {}).setdefault(ident, time.monotonic())
    ml = mob.get_actor_location() if u.SystemLibrary.is_valid(mob) else u.Vector()
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.Actor):
        cn = a.get_class().get_name()
        if not any(cn.startswith(k) for k in HB_CLS):
            continue
        key = a.get_path_name()
        if key in seen:
            continue
        seen.add(key)
        o, ext = a.get_actor_bounds(False)
        item = {'t': round(time.monotonic() - t0, 2), 'cls': cn.replace('_C', ''), 'd': round((o - ml).length()),
                'ext': [round(ext.x), round(ext.y), round(ext.z)]}
        for pn in ('Radius', 'HalfAngle', 'Length', 'Width', 'Lifetime'):
            try:
                item[pn] = round(float(a.get_editor_property(pn)), 1)
            except Exception:
                pass
        try:
            sp = a.get_component_by_class(u.PaperFlipbookComponent)
            if sp and sp.get_flipbook():
                item['fb'] = sp.get_flipbook().get_name()
                b = sp.bounds
                item['fb_ext'] = [round(b.box_extent.x), round(b.box_extent.y), round(b.box_extent.z)]
        except Exception:
            pass
        try:
            sc = a.get_component_by_class(u.SphereComponent)
            if sc:
                item['sphere'] = round(sc.get_scaled_sphere_radius(), 1)
        except Exception:
            pass
        rec.append(item)
    if 'GiantStoneGolem' in ident and u.SystemLibrary.is_valid(mob) and not state.get('parry_hit'):
        try:
            if mob.get_editor_property('bGuarding'):
                state['parry_hit'] = True
                damage(mob, 10.)
                rec.append({'t': round(time.monotonic() - t0, 2), 'cls': 'PLAYER_HIT_DURING_GUARD'})
        except Exception as ex:
            rec.append({'err': str(ex)})

def watch(boss, ident, seconds, used, tag):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not u.SystemLibrary.is_valid(boss):
            break
        try:
            idx = boss.get_editor_property('CurrentAttackIndex')
            if idx is not None and idx >= 0:
                import re
                m = re.search(r'AttackId_[^=]*="?([^",)]+)', boss.get_editor_property('Attacks')[idx].export_text())
                aid = m.group(1) if m else str(idx)
                if aid not in used:
                    used.append(aid)
                    note(f'{ident} uses {aid}')
        except Exception as ex:
            if 'aid_err' not in state:
                state['aid_err'] = str(ex)
                note('attack read error ' + str(ex))
        if PROJ and time.monotonic() - state['last_proj'] >= 0.25:
            state['last_proj'] = time.monotonic()
            proj_check()
            rain_check()
            tornado_check()
            beam_check()
            sword_check()
            fx_check()
            z_check()
            zone_shot()
        if HB:
            hb_audit(boss, tag)
        if SHOTS and time.monotonic() - state['last_shot'] >= SHOT_EVERY:
            state['last_shot'] = time.monotonic()
            shot(f'{tag}')
        try:
            hc = state['player'].get_health_component()
            if hc.get_current_health() < hc.get_max_health() * 0.8:
                if hasattr(hc, 'restore_health'):
                    hc.restore_health(hc.get_max_health(), u.ARSourceInfo())
                else:
                    hc.set_editor_property('CurrentHealth', hc.get_max_health())
        except Exception as ex:
            if 'heal_err' not in state:
                state['heal_err'] = str(ex)
                note('heal error ' + str(ex))
        # keep the player next to the boss so it fights
        try:
            pl, bl = state['player'].get_actor_location(), boss.get_actor_location()
            if (pl - bl).length() > 700:
                state['player'].set_actor_location(bl + u.Vector(0, 450, 0), False, True)
        except Exception:
            pass
        yield .1


def suite():
    for _ in range(200):
        if runtime().get_current_host() and not runtime().is_busy():
            break
        yield .05
    r = runtime()
    if os.environ.get('HITCH_DUMP') == '1':
        for cmd in ('t.HitchFrameTimeThreshold 60', 'stat dumphitches'):
            u.SystemLibrary.execute_console_command(state['world'], cmd)
    # the player stays a valid combat target (damage on) and is healed back every tick of the watch loop
    if os.environ.get('MOBS'):   # 2026-11-28 mob gallery: each regular enemy alone next to the player in the start room
        secs = float(os.environ.get('MOB_SECS', '14'))
        for rel in os.environ['MOBS'].split(','):
            c = u.load_class(None, f'/Game/Game/Objects/Characters/Enemies/Blueprints/{rel}.{rel.split("/")[-1]}_C')
            if not c:
                note('no class ' + rel)
                continue
            pl = state['player'].get_actor_location()
            mob = u.ARMapRuntimeTestLibrary.spawn_probe_actor(state['world'], c, u.Transform(pl + u.Vector(380, 0, 0), u.Rotator(), u.Vector(1, 1, 1)))
            if not mob:
                note('spawn failed ' + rel)
                continue
            try:
                mob.spawn_default_controller()
            except Exception:
                pass
            ident = rel.split('/')[-1]
            state['cur_room'] = 'MOB ' + ident
            note(ident + ' gallery start')
            used = []
            yield from watch(mob, ident, secs, used, ident)
            state['visits'].append({'boss': ident, 'attacks_p1': used})
            if u.SystemLibrary.is_valid(mob):
                mob.destroy_actor()
            yield .3
        return
    layout = r.get_layout()
    rooms = [(coord(x.coord), r.get_room_definition_at(x.coord)) for x in layout.rooms if x.distance == 1]
    for target, room in sorted(rooms):
        ident = str(room.get_editor_property('VariantId'))
        if ONLY and not any(o in ident for o in ONLY):
            continue
        cls = u.load_class(None, room.get_editor_property('SpawnRules')[0].get_editor_property('Candidates')[0]
                           .get_editor_property('EnemyClass').get_path_name())
        yield from move(target)
        boss = None
        for _ in range(100):
            alive = [x for x in u.GameplayStatics.get_all_actors_of_class(state['world'], cls) if not x.get_health_component().is_dead()]
            if alive:
                boss = alive[0]
                break
            yield .05
        if boss is None:
            note(ident + ' NO BOSS')
            continue
        note(ident + ' fight start')
        state['cur_room'] = ident
        used = []
        yield from watch(boss, ident, SOAK, used, ident)
        visit = {'boss': ident, 'attacks_p1': list(used)}
        try:
            bc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_CoreBlast.BP_CoreBlast_C')
            allb = u.GameplayStatics.get_all_actors_of_class(state['world'], bc)
            visit['coreblast_total_hidden'] = [len(allb), sum(1 for a in allb if a.get_editor_property('bHidden'))]
            visit['coreblast_pool'] = len(boss.get_editor_property('ZAll')) if 'DungeonCore' in ident else None
        except Exception as ex:
            visit['coreblast_err'] = str(ex)
        for vn in ('RoomHalfX', 'RoomHalfY', 'RainEdgeMargin', 'RainGridCols', 'RainGridRows'):
            try:
                visit[vn] = boss.get_editor_property(vn)
            except Exception:
                pass
        if 'Arthur' in ident:   # rain bundle: followers must take no damage, the leader does
            rc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurRainSword.BP_ArthurRainSword_C')
            for a in u.GameplayStatics.get_all_actors_of_class(state['world'], rc):
                kind = 'follower' if a.get_editor_property('Leader') else 'leader'
                if kind + '_dmg' in visit or a.get_health_component().is_dead():
                    continue
                h0 = a.get_health_component().get_current_health()
                rq = u.ARCombatDamageRequest()
                for k, v in {'Attacker': state['player'], 'Target': a, 'BaseDamage': 50.0, 'bGuaranteedHit': True,
                             'bApplyEvasion': False, 'bCanCrit': False}.items():
                    rq.set_editor_property(k, v)
                res = u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], rq)
                visit[kind + '_dmg'] = [round(h0 - a.get_health_component().get_current_health(), 1), str(res.get_editor_property('Outcome'))]
        if 'DungeonCore' in ident and os.environ.get('CORE_CHECK') == '1':
            hc = boss.get_health_component()
            mxh = hc.get_max_health()
            cap = boss.get_component_by_class(u.CapsuleComponent)
            visit['core_collision'] = str(cap.get_collision_enabled()) if cap else None
            h0 = hc.get_current_health()
            rq = u.ARCombatDamageRequest()
            for k, v in {'Attacker': state['player'], 'Target': boss, 'BaseDamage': 100.0}.items():
                rq.set_editor_property(k, v)
            res = u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], rq)
            visit['core_hit'] = [round(h0 - hc.get_current_health(), 1), str(res.get_editor_property('Outcome'))]
            # clear waves by killing wave enemies, watch health ratio and the classes seen
            seen_cls, ratios = {}, []
            for wave in range(4):
                for _ in range(60):
                    alive = [e for e in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy)
                             if e != boss and not e.get_health_component().is_dead()]
                    if alive:
                        break
                    yield .1
                names = sorted(e.get_class().get_name().replace('BP_', '').replace('_C', '') for e in alive)
                seen_cls[f'wave{wave + 1}'] = names
                yield .3
                for e in alive:
                    if u.SystemLibrary.is_valid(e):
                        damage(e, 10000000.)
                yield 1.5
                ratios.append(round(hc.get_current_health() / mxh, 3))
            visit['core_waves'] = seen_cls
            visit['core_health_ratio_after_waves'] = ratios
        if 'DungeonCore' in ident and os.environ.get('CORE_KILL') == '1':   # 2026-12-01: core death must take its wave monsters
            for _ in range(80):
                alive = [e for e in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy)
                         if e != boss and not e.get_health_component().is_dead()]
                if alive:
                    break
                yield .1
            yield 1.0
            visit['core_kill_before'] = len(alive)
            visit['core_summons_before'] = len(boss.get_editor_property('SummonedActors'))
            visit['core_parent'] = str(boss.get_class().get_super_class().get_name()) if hasattr(boss.get_class(), 'get_super_class') else '?'
            cores = [e for e in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy) if 'DungeonCore' in e.get_class().get_name()]
            visit['core_count'] = [(c_.get_name(), c_ == boss, len(c_.get_editor_property('SummonedActors')),
                                    [x.get_name() for x in c_.get_editor_property('SummonedActors')][:3]) for c_ in cores]
            visit['alive_names'] = [e.get_name() for e in alive][:8]
            if os.environ.get('CORE_KILL_DIRECT') == '1':
                boss.call_method('KillSummons')
                yield .2
                visit['core_after_direct'] = len([e for e in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy) if e != boss])
            damage(boss, 100000000.)
            yield .1
            if u.SystemLibrary.is_valid(boss):
                visit['core_summons_after'] = len(boss.get_editor_property('SummonedActors'))
                visit['core_dead_handled'] = str(boss.get_editor_property('bDeadHandled'))
            yield 2.0
            left = [e for e in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy) if e != boss]
            visit['core_kill_left'] = [(e.get_class().get_name(), e.get_health_component().is_dead()) for e in left]
            visit['core_dead'] = (not u.SystemLibrary.is_valid(boss)) or boss.get_health_component().is_dead()
        if os.environ.get('GROGGY_CHECK') == '1' and u.SystemLibrary.is_valid(boss):   # force the groggy gauge to break
            sc = boss.get_component_by_class(u.ARStaggerComponent)
            sc.reset_groggy_gauge(1.0)
            rq = u.ARCombatDamageRequest()
            for k, v in {'Attacker': state['player'], 'Target': boss, 'BaseDamage': 20.0, 'bGuaranteedHit': True,
                         'bApplyEvasion': False, 'bCanCrit': False, 'bApplyGroggyDamage': True}.items():
                rq.set_editor_property(k, v)
            u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], rq)
            seq = []
            t0 = time.monotonic()
            end = t0 + 5.5
            while time.monotonic() < end:
                try:
                    nm = boss.get_editor_property('Sprite').get_flipbook().get_name()
                except Exception:
                    nm = '?'
                if not seq or seq[-1].split(' ', 1)[1] != nm:
                    seq.append(f'{time.monotonic() - t0:.1f}s {nm}')
                yield .05
            visit['groggy_anims'] = seq
            visit['groggy_now'] = round(sc.get_current_groggy(), 1)
        if os.environ.get('KNOCK_CHECK') == '1' and 'Arthur' in ident:   # fire the phase-2 knockback directly and trace the player
            pl = state['player']
            pl.set_actor_location(boss.get_actor_location() + u.Vector(0, 250, 0), False, True)
            yield .3
            boss.call_method('Evt_P2Knock')
            tr = []
            end = time.monotonic() + 3.0
            while time.monotonic() < end:
                cm = pl.get_movement_component()
                loc = pl.get_actor_location()
                ctx = runtime().get_context()
                tr.append(f"{str(cm.get_editor_property('movement_mode')).split('.')[-1][5:9]} v{cm.get_editor_property('velocity').length():.0f}"
                          f" ({loc.x:.0f},{loc.y:.0f},{loc.z:.0f}) room{coord(ctx.room_key.coord)} grav{cm.get_editor_property('gravity_scale')}"
                          f" col{pl.get_actor_enable_collision()}")
                yield .1
            visit['knock_trace'] = tr
            visit['boss_loc'] = str(boss.get_actor_location())
        if 'Arthur' in ident and u.SystemLibrary.is_valid(boss):
            hc = boss.get_health_component()
            mx = hc.get_max_health() if hasattr(hc, 'get_max_health') else 10000
            damage(boss, max(1.0, hc.get_current_health() - mx * 0.45) if hasattr(hc, 'get_current_health') else mx * 0.55)
            note('Arthur damaged to 45 %')
            used2 = []
            trace = []
            for _ in range(30):   # the transform knockback: player movement mode / speed for 3 s
                cm = state['player'].get_movement_component()
                trace.append(f"{str(cm.get_editor_property('movement_mode')).split('.')[-1][:8]}/{cm.get_editor_property('velocity').length():.0f}")
                yield .1
            visit['p2_knock_trace'] = trace[::3]
            yield from watch(boss, ident, 6.0 + SOAK2, used2, ident + '_P2')
            cm = state['player'].get_movement_component()
            visit['player_after_p2'] = str(cm.get_editor_property('movement_mode'))
            visit['attacks_p2'] = used2
            pv = {}
            for vn in ('CrescentShots', 'CrescentInterval', 'FeatherVolleys', 'FeatherCount', 'FeatherVolleyInterval', 'FeatherWarn',
                       'SlashLines', 'SlashRounds', 'SlashStagger', 'SlashRoundGap', 'SlashFinalWarn', 'SpikeCount', 'SpikeInterval',
                       'SpikeWarn', 'SpikeArmCount', 'BlinkSlashCount', 'BlinkSlashGap', 'ArthurSlashTele', 'VolleyCount', 'VolleyRounds',
                       'VolleyInterval', 'VolleyAim', 'VolleyRoundGap', 'WhirlHits', 'WhirlInterval', 'RainZoneCount', 'RainAutoMin',
                       'RainAutoMax', 'RainSwordWarn', 'BeamWarn', 'BeamActive', 'SafeWarn', 'PullDelay', 'PullStunDelay', 'TeleportHideTime',
                       'BackstabGap', 'BackstabCount'):
                try:
                    pv[vn] = round(float(boss.get_editor_property(vn)), 3)
                except Exception:
                    pass
            try:
                pv['ATTACK_SPEED'] = u.ARStatsBlueprintLibrary.get_final_stat(boss, u.ARStatType.ATTACK_SPEED)
            except Exception as ex:
                pv['ATTACK_SPEED'] = str(ex)
            visit['p2_vars'] = pv
            try:
                visit['phase2'] = bool(boss.get_editor_property('bPhase2'))
                visit['anim_idle'] = boss.get_editor_property('AnimIdleR').get_name()
                visit['sprite_now'] = boss.get_editor_property('Sprite').get_flipbook().get_name()
            except Exception as ex:
                visit['phase2_err'] = str(ex)
        state['visits'].append(visit)
        # clear the room
        until = time.monotonic() + 90
        enc = r.get_current_host().get_owner().get_component_by_class(u.ARMapEncounterComponent)
        while enc.get_encounter_state() != u.ARMapRoomState.CLEARED and time.monotonic() < until:
            for e in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy):
                if u.SystemLibrary.is_valid(e) and not e.get_health_component().is_dead():
                    damage(e, 10000000.)
            yield .2
        note(ident + ' cleared=' + str(enc.get_encounter_state() == u.ARMapRoomState.CLEARED))
        state['cur_room'] = None
        yield 1.0
        left = []
        for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.Actor):
            cn = a.get_class().get_name()
            if 'Totem' in cn:
                left.append(cn)
            elif 'LoopFX' in cn:
                fbs = [c.get_flipbook().get_name() for c in a.get_components_by_class(u.PaperFlipbookComponent) if c.get_flipbook()]
                if any('Barrier' in f for f in fbs) or a.get_game_time_since_creation() > 15:
                    left.append(cn + ':' + ','.join(fbs))
        visit['left_after_clear'] = left
        en = u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy)
        visit['enemy_actors_1s_after_clear'] = [f"{a.get_class().get_name()} dead={a.get_health_component().is_dead()} hidden={a.get_editor_property('bHidden')}" for a in en][:20]
        visit['enemy_actor_count'] = len(en)
        yield from move((0, 0))


def finish(ok, err=None):
    state['phase'] = 'ending'
    (OUT / 'report.json').write_text(json.dumps({'success': ok, 'hb': state.get('hb', {}), 'error': err, 'visits': state['visits'], 'log': state['log'],
                                                 'projectiles': state['proj'], 'fx': state.get('fx', {}), 'frames': state.get('frames', {}), 'enemy_z': state.get('enemy_z', {}), 'swords': state.get('swords', {}), 'anim': state.get('anim', {}), 'anim_err': state.get('anim_err')},
                                                ensure_ascii=False, indent=2), encoding='utf-8')
    LEVEL.editor_request_end_play()


def tick(dt):
    if state.get('phase') == 'running' and state.get('cur_room'):
        fr = state.setdefault('frames', {}).setdefault(state['cur_room'], {'n': 0, 'sum': 0.0, 'max': 0.0, 'over33': 0, 'over50': 0, 'over100': 0, 'actors': 0})
        fr['n'] += 1
        fr['sum'] += dt
        fr['max'] = max(fr['max'], dt)
        fr['over33'] += dt > 0.0333
        fr['over50'] += dt > 0.05
        fr['over100'] += dt > 0.1
        if fr['n'] % 60 == 0:
            try:
                fr['actors'] = max(fr['actors'], len(u.GameplayStatics.get_all_actors_of_class(state['world'], u.Actor)))
            except Exception:
                pass
    if ANIM and state.get('phase') == 'running' and state.get('world') and state.get('cur_room'):
        try:
            anim_audit()
        except Exception as ex:
            if 'anim_err' not in state:
                state['anim_err'] = traceback.format_exc()
                note('anim audit error ' + str(ex))
    if state['busy']:
        return
    if state['phase'] == 'ending':
        if not EDITOR.get_game_world():
            u.unregister_slate_post_tick_callback(callback)
            state.clear()
            u.SystemLibrary.quit_editor()
        return
    state['busy'] = True
    try:
        if state['phase'] == 'waiting':
            w = EDITOR.get_game_world()
            if w:
                pawn = u.GameplayStatics.get_player_character(w, 0)
                mgr = u.GameplayStatics.get_all_actors_of_class(w, u.load_class(None, '/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C'))
                if pawn and mgr:
                    rt = mgr[0].get_component_by_class(u.ARMapRuntimeComponent)
                    state.update(world=w, player=pawn, runtime=rt, gen=suite(), phase='running', t0=time.monotonic(), next=0.)
        elif state['phase'] == 'running':
            if time.monotonic() >= state['next']:
                try:
                    d = next(state['gen'])
                    state['next'] = time.monotonic() + (d or 0)
                except StopIteration:
                    finish(True)
        if time.monotonic() - state.get('t0', time.monotonic()) > 900:
            raise RuntimeError('soak timeout')
    except Exception:
        finish(False, traceback.format_exc())
    finally:
        if state:
            state['busy'] = False


assert LEVEL.load_level(MAP)
callback = u.register_slate_post_tick_callback(tick)
u.EditorPythonScripting.set_keep_python_script_alive(True)
LEVEL.editor_request_begin_play()
