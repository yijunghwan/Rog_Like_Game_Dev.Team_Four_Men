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
    if d == (0, 0):   # 2026-12-04: already in that room (wolf phase-2 re-entry)
        return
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


TELE = os.environ.get('TELE_AUDIT') == '1'   # 2026-12-04: every telegraph / warning visual still drawn by an engine material


def tele_audit():
    w = state['world']
    seen = state.setdefault('tele_seen', set())
    agg = state.setdefault('tele', {})
    for a in u.GameplayStatics.get_all_actors_of_class(w, u.Actor):
        an = a.get_name()
        if an in seen:
            continue
        cn = a.get_class().get_name().replace('_C', '')
        mats = []
        for c in a.get_components_by_class(u.MeshComponent):
            try:
                if not c.is_visible():
                    continue
                for i in range(c.get_num_materials()):
                    m = c.get_material(i)
                    if m:
                        mats.append(m.get_path_name().split('.')[-1])
            except Exception:
                pass
        if 'Telegraph' not in cn and not any('Telegraph' in m or 'Warn' in m for m in mats):
            continue
        if a.get_game_time_since_creation() < 0.06:   # let BeginPlay finish (art spawn / plane hide)
            continue
        seen.add(an)
        prm = []
        for v in ('Radius', 'HalfAngle', 'Shape', 'InnerRadius', 'Length', 'Width', 'Duration'):
            try:
                x = a.get_editor_property(v)
                prm.append(f'{v}={round(x, 1) if isinstance(x, float) else x}')
            except Exception:
                pass
        art = None
        try:
            art = a.get_editor_property('ArtActor')
        except Exception:
            pass
        has_art = bool(art) and u.SystemLibrary.is_valid(art)
        own = ''
        for g in ('get_owner', 'get_instigator'):
            try:
                o = getattr(a, g)()
                if o:
                    own = o.get_class().get_name().replace('_C', '')
                    break
            except Exception:
                pass
        aid = ''
        try:
            oo = a.get_owner() or a.get_instigator()
            idx = oo.get_editor_property('CurrentAttackIndex')
            if idx is not None and idx >= 0:
                import re
                m = re.search(r'AttackId_[^=]*="?([^",)]+)', oo.get_editor_property('Attacks')[idx].export_text())
                aid = m.group(1) if m else ''
        except Exception:
            pass
        k = f"{state.get('cur_room')} | {own}:{aid} | {cn} | {' '.join(prm)} | art={has_art} | mats={','.join(sorted(set(mats)))}"
        if not has_art:   # 2026-12-06: age at first sight (slow PIE frames can skip past a short telegraph's art life)
            state.setdefault('tele_noart', []).append(f"{own}:{aid} {cn} age={a.get_game_time_since_creation():.2f}")
        agg[k] = agg.get(k, 0) + 1



WATER = os.environ.get('WATER_CHECK') == '1'   # 2026-12-04: ork lord water chain - spawn time of each ball and its aim vs the player


def water_check():
    w = state['world']
    seen = state.setdefault('water_seen', set())
    log = state.setdefault('water', [])
    for a in u.GameplayStatics.get_all_actors_of_class(w, u.Actor):
        cn = a.get_class().get_name()
        if a.get_name() in seen:
            continue
        if 'LoopFX' in cn:
            fbn = ''
            for c in a.get_components_by_class(u.PaperFlipbookComponent):
                if c.get_flipbook():
                    fbn = c.get_flipbook().get_name()
            if 'Lightning' in fbn or 'GiantGolemKnight_Guard' in fbn or 'GiantGolemKnight_Parry' in fbn:
                seen.add(a.get_name())
                log.append([fbn, round(u.GameplayStatics.get_time_seconds(w), 2), None])
            continue
        if 'GiantStoneGolem' in cn:
            try:
                g_ = a.get_editor_property('bGuarding')
            except Exception:
                g_ = False
            k_ = 'gg_hit_' + a.get_name()
            if g_ and not state.get(k_):
                state[k_] = u.GameplayStatics.get_time_seconds(w)
            if g_ and state.get(k_) and u.GameplayStatics.get_time_seconds(w) - state[k_] > 0.6 and not state.get(k_ + 'done'):
                state[k_ + 'done'] = True
                damage(a, 5.0)
                log.append(['player hits guarding golem', round(u.GameplayStatics.get_time_seconds(w), 2), None])
            if not g_:
                state.pop(k_, None)
                state.pop(k_ + 'done', None)
            continue
        if 'LordWaterOrb' not in cn and 'EarthStone' not in cn and 'GolemBolt' not in cn:
            continue
        seen.add(a.get_name())
        try:
            v = a.get_velocity()
            pl = state['player'].get_actor_location() - a.get_actor_location()
            import math
            ang = math.degrees(math.atan2(v.y, v.x) - math.atan2(pl.y, pl.x))
            ang = (ang + 180) % 360 - 180
        except Exception:
            ang = None
        log.append([cn.replace('_C', ''), round(u.GameplayStatics.get_time_seconds(w), 2), None if ang is None else round(ang, 1)])


def watch(boss, ident, seconds, used, tag):
    end = time.monotonic() + seconds
    if os.environ.get('ONLY_ATK') and u.SystemLibrary.is_valid(boss):   # 2026-12-06: keep only these attack ids on the boss instance
        try:
            keep = os.environ['ONLY_ATK'].split(',')
            al = [a for a in boss.get_editor_property('Attacks') if any(f'"{k}"' in a.export_text() for k in keep)]
            if al:
                boss.set_editor_property('Attacks', al)
                note(f'{ident} attacks limited to {keep} ({len(al)})')
        except Exception as ex:
            note('ONLY_ATK error ' + str(ex))
    while time.monotonic() < end:
        if not u.SystemLibrary.is_valid(boss):
            note(f'{ident} watch end: boss invalid')   # 2026-12-06 diagnose early ends
            break
        try:
            idx = boss.get_editor_property('CurrentAttackIndex')
            if idx is not None and idx < 0:
                if os.environ.get('ATK_TIMELINE') == '1' and state.get('last_idx', -1) >= 0:
                    state.setdefault('timeline', {}).setdefault(ident + tag, []).append([round(u.GameplayStatics.get_time_seconds(state['world']), 2), 'END'])
                state['last_idx'] = idx   # 2026-12-04: the same attack again after idle is a new start
            if idx is not None and idx >= 0:
                import re
                m = re.search(r'AttackId_[^=]*="?([^",)]+)', boss.get_editor_property('Attacks')[idx].export_text())
                aid = m.group(1) if m else str(idx)
                if os.environ.get('ATK_TIMELINE') == '1':   # 2026-12-04: every attack start with game time (SafeBlast charge check)
                    tl = state.setdefault('timeline', {}).setdefault(ident + tag, [])
                    if not tl or tl[-1][1] != aid or state.get('last_idx') != idx:
                        tl.append([round(u.GameplayStatics.get_time_seconds(state['world']), 2), aid])
                state['last_idx'] = idx
                if aid not in used:
                    used.append(aid)
                    note(f'{ident} uses {aid}')
        except Exception as ex:
            if 'aid_err' not in state:
                state['aid_err'] = str(ex)
                note('attack read error ' + str(ex))
        if os.environ.get('MOVE_CHECK') == '1':   # 2026-12-04: boss speed while a skill chain still runs (still skills / no overlap)
            try:
                wt = u.GameplayStatics.get_time_seconds(state['world'])
                v = boss.get_velocity()
                sp = round((v.x * v.x + v.y * v.y) ** 0.5, 1)
                act = [str(n) for n in boss.get_editor_property('GroggyCancelEvents')
                       if u.SystemLibrary.is_timer_active(boss, str(n))]
                bu = boss.get_editor_property('SkillBusyUntil')
                cur = boss.get_editor_property('CurrentAttackIndex')
                ca = ''
                if cur is not None and cur >= 0:
                    import re
                    m = re.search(r'AttackId_[^=]*="?([^",)]+)', boss.get_editor_property('Attacks')[cur].export_text())
                    ca = m.group(1) if m else str(cur)
                state.setdefault('move', {}).setdefault(ident + tag, []).append(
                    [round(wt, 2), ca, sp, act, round(bu - wt, 2) if bu > wt else 0])
            except Exception as ex:
                if 'move_err' not in state:
                    state['move_err'] = str(ex)
                    note('move check error ' + str(ex))
        if os.environ.get('LEAP_TRACE') == '1':   # 2026-12-04: wolf leap / dash feel - every frame position, body picture, move mode
            try:
                wt = u.GameplayStatics.get_time_seconds(state['world'])
                cur = boss.get_editor_property('CurrentAttackIndex')
                ca = ''
                if cur is not None and cur >= 0:
                    import re
                    m = re.search(r'AttackId_[^=]*="?([^",)]+)', boss.get_editor_property('Attacks')[cur].export_text())
                    ca = m.group(1) if m else str(cur)
                if ca in os.environ.get('TRACE_IDS', 'Leap,Dash,Bite').split(',') or state.get('lt_tail', 0) > wt:
                    if os.environ.get('BITE_MOVE') == '1' and ca == 'Bite':   # 2026-12-06: after bite 1 lands, side-step the player 3 m once
                        hl = boss.get_editor_property('ComboHitsLeft')
                        pend = boss.get_editor_property('bComboHitPending')
                        if pend:
                            state['bite_seen_pend'] = True
                        elif state.get('bite_seen_pend') and hl and hl >= 1 and not state.get('bite_moved'):
                            state['bite_moved'] = True
                            pl = state['player']
                            d = boss.get_editor_property('AttackDirection')
                            side = u.Vector(-d.y, d.x, 0.) * 300.
                            pl.set_actor_location(pl.get_actor_location() + side, False, False)
                            note(f'BITE_MOVE t {wt:.2f} hits left {hl} dir {d.x:.2f},{d.y:.2f} side {side.x:.0f},{side.y:.0f}')
                    elif os.environ.get('BITE_MOVE') == '1' and not ca:
                        state['bite_seen_pend'] = state['bite_moved'] = False
                    if ca:
                        state['lt_tail'] = wt + 0.6
                    lo = boss.get_actor_location()
                    sp = boss.get_editor_property('Sprite')
                    fb = sp.get_flipbook()
                    mv = boss.get_component_by_class(u.CharacterMovementComponent).get_editor_property('movement_mode')
                    lp = None
                    try:
                        lp = boss.get_editor_property('bLeaping')
                    except Exception:
                        pass
                    extra = []
                    for fn in (lambda: boss.get_editor_property('ActionComp').is_action_active(boss.get_editor_property('CurrentAttackHandle')),
                               lambda: boss.get_editor_property('LeapIndex'),
                               lambda: (lambda d: [round(d.x, 2), round(d.y, 2)])(boss.get_editor_property('AttackDirection')),
                               lambda: boss.get_editor_property('DashRemaining'),
                               lambda: [str(n) for n in boss.get_editor_property('GroggyCancelEvents') if u.SystemLibrary.is_timer_active(boss, str(n))]):
                        try:
                            extra.append(fn())
                        except Exception as ex2:
                            extra.append('err ' + str(ex2)[:60])
                    state.setdefault('leap', {}).setdefault(ident + tag, []).append(
                        [round(wt, 3), ca, round(lo.x), round(lo.y), round(lo.z), str(mv).split('.')[-1], fb.get_name() if fb else None,
                         round(sp.get_playback_position(), 3), lp] + extra)
            except Exception as ex:
                if 'leap_err' not in state:
                    state['leap_err'] = str(ex)
                    note('leap trace error ' + str(ex))
        if os.environ.get('BEAM_FB') == '1' and 'Arthur' in ident:   # 2026-12-06f: '난도질 이미지가 레이저를 사용하는거 같은데' - beam actors' shown flipbooks
            try:
                wt = u.GameplayStatics.get_time_seconds(state['world'])
                if wt - state.get('bfb_t', -9) >= 0.1:
                    state['bfb_t'] = wt
                    cur = boss.get_editor_property('CurrentAttackIndex')
                    ca = ''
                    if cur is not None and cur >= 0:
                        import re
                        m = re.search(r'AttackId_[^=]*="?([^",)]+)', boss.get_editor_property('Attacks')[cur].export_text())
                        ca = m.group(1) if m else str(cur)
                    bc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurBeam.BP_ArthurBeam_C')
                    seen = state.setdefault('beamfb', {})
                    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], bc):
                        for c in a.get_components_by_class(u.PaperFlipbookComponent):
                            f = c.get_flipbook()
                            key = f"{ca}|{c.get_name()}|{f.get_name() if f else None}|{c.is_visible()}|{not a.is_hidden_ed()}"
                            seen[key] = seen.get(key, 0) + 1
                        for c in a.get_components_by_class(u.PrimitiveComponent):
                            if not isinstance(c, u.PaperFlipbookComponent) and c.is_visible():
                                key = f"{ca}|PRIM {c.get_class().get_name()} {c.get_name()}"
                                seen[key] = seen.get(key, 0) + 1
            except Exception as ex:
                if 'bfb_err' not in state:
                    state['bfb_err'] = str(ex)
                    note('beam fb error ' + str(ex))
        if os.environ.get('WOLF_CHECK') == '1' and 'Wolf' in ident:   # 2026-12-06c: bite telegraph place vs hitbox place, roar buff on summons
            try:
                wt = u.GameplayStatics.get_time_seconds(state['world'])
                wc = state.setdefault('wolfchk', {'tele': [], 'hit': [], 'spd': [], 'seen': []})
                at = boss.get_editor_property('ActiveTelegraph')
                if at and u.SystemLibrary.is_valid(at):
                    nm = at.get_name()
                    lo = at.get_actor_location()
                    if not wc['tele'] or wc['tele'][-1][1] != nm:
                        wc['tele'].append([round(wt, 3), nm, round(lo.x), round(lo.y), boss.get_editor_property('ComboHitsLeft')])
                    else:
                        wc['tele'][-1][5:] = [round(wt, 3)]
                hbc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyHitbox.BP_EnemyHitbox_C')
                for h in u.GameplayStatics.get_all_actors_of_class(state['world'], hbc):
                    if h.get_name() not in wc['seen']:
                        wc['seen'].append(h.get_name())
                        lo = h.get_actor_location()
                        wc['hit'].append([round(wt, 3), h.get_name(), round(lo.x), round(lo.y)])
                if wt - state.get('wspd_t', -9) >= 0.5:
                    state['wspd_t'] = wt
                    ebc = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase.BP_EnemyBase_C')
                    row = [round(wt, 2)]
                    for e in u.GameplayStatics.get_all_actors_of_class(state['world'], ebc):
                        cm = e.get_component_by_class(u.CharacterMovementComponent)
                        row.append([e.get_name()[-22:], round(cm.get_editor_property('max_walk_speed'))])
                    wc['spd'].append(row)
            except Exception as ex:
                if 'wolfchk_err' not in state:
                    state['wolfchk_err'] = str(ex)
                    note('wolf check error ' + str(ex))
        if os.environ.get('LISTEN_CHECK') == '1' and not state.get('listen_done'):   # 2026-12-04: listener (camera) vs enemy distance
            try:
                pc = u.GameplayStatics.get_player_controller(state['world'], 0)
                lp = cm0 = u.GameplayStatics.get_player_camera_manager(state['world'], 0).get_camera_location()
                cm = u.GameplayStatics.get_player_camera_manager(state['world'], 0).get_camera_location()
                el = boss.get_actor_location()
                pl = state['player'].get_actor_location()
                state['listen'] = {'listener': str(lp), 'camera': str(cm), 'enemy': str(el), 'player': str(pl),
                                   'listener_override': str(getattr(pc, 'get_editor_property')('bOverrideAudioListener') if False else ''),
                                   'camera_to_enemy_cm': round((cm - el).length(), 1), 'camera_to_player_cm': round((cm - pl).length(), 1)}
            except Exception as ex:
                state['listen'] = {'err': str(ex)}
            state['listen_done'] = True
            u.log_warning('[Listen] ' + json.dumps(state['listen']))
        if os.environ.get('SND_DUMP') == '1' and time.monotonic() - state.get('last_snd', 0.) >= float(os.environ.get('SND_EVERY', '0.3')):   # 2026-12-04 active sounds -> log
            state['last_snd'] = time.monotonic()
            u.SystemLibrary.execute_console_command(state['world'], 'au.DumpActiveSounds')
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
            if os.environ.get('BIGHP') == '1':   # 2026-12-04: balance table 1 - player survives bursts, record the biggest 0.1 s loss
                if not state.get('bighp_done'):
                    state['bighp_done'] = True
                    state['player_base_max'] = hc.get_max_health()
                    spec = u.ARStatModifierSpec()
                    spec.set_editor_property('stat_type', u.ARStatType.MAX_HEALTH)
                    spec.set_editor_property('operation', u.ARStatModifierOperation.FLAT)
                    spec.set_editor_property('value', 1000000.0)
                    u.ARStatsBlueprintLibrary.apply_stat_modifier(state['player'], spec)
                    hc.restore_health(hc.get_max_health(), u.ARSourceInfo())
                    state['last_hp'] = hc.get_current_health()
                cur = hc.get_current_health()
                drop = state.get('last_hp', cur) - cur
                bd = state.setdefault('burst', {}).setdefault(ident + tag, [0, 0.0])
                if drop > bd[1]:
                    bd[0], bd[1] = round(u.GameplayStatics.get_time_seconds(state['world']), 2), round(drop, 1)
                state.setdefault('dmg_total', {}).setdefault(ident + tag, 0.0)
                if drop > 0:
                    state['dmg_total'][ident + tag] += drop
                    if os.environ.get('DROP_LOG') == '1':   # 2026-12-06: every player HP loss with the boss attack / whirl tick / distance
                        try:
                            wh = boss.get_editor_property('WhirlHit')
                        except Exception:
                            wh = None
                        state.setdefault('drops', []).append([round(u.GameplayStatics.get_time_seconds(state['world']), 2), round(drop, 1),
                                                              state.get('last_idx'), wh, round(boss.get_distance_to(state['player']), 0)])
                if cur < hc.get_max_health() * 0.8:
                    hc.restore_health(hc.get_max_health(), u.ARSourceInfo())
                state['last_hp'] = hc.get_current_health()
            elif hc.get_current_health() < hc.get_max_health() * 0.8:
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
    u.log_warning('[Soak] suite start')   # 2026-12-06 diagnose early ends
    for _ in range(200):
        if runtime().get_current_host() and not runtime().is_busy():
            break
        yield .05
    r = runtime()
    if os.environ.get('DMG_LOG') == '1':   # 2026-12-06: every damage the player receives (name, time) -> same-name gap check
        try:
            sub = state['player'].get_health_component()   # OnDamageApplied(Target, Result)
            dl = state.setdefault('dmglog', [])

            def _on_recv(subject, res):
                try:
                    if subject != state['player']:
                        return
                    hc = res.get_editor_property('hit_context')
                    dl.append([round(u.GameplayStatics.get_time_seconds(state['world']), 3), str(hc.get_editor_property('damage_name_snapshot')),
                               str(res.get_editor_property('outcome')).split('.')[-1], res.get_editor_property('final_damage')])
                except Exception as ex:
                    state.setdefault('dmglog_err', str(ex))
            state['_dmg_cb'] = _on_recv
            sub.on_damage_applied.add_callable(_on_recv)
            note('dmg log bound')
        except Exception as ex:
            note('dmg log bind error ' + str(ex))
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
            if os.environ.get('TOR_TEST') == '1':   # 2026-12-04: tornado contact damage - player inside the body vs outside
                tcls = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_Tornado.BP_Tornado_C')
                hc = state['player'].get_health_component()
                tres = []
                end = time.monotonic() + secs
                while time.monotonic() < end and len(tres) < 2:
                    ts = list(u.GameplayStatics.get_all_actors_of_class(state['world'], tcls))
                    if not ts:
                        yield .05
                        continue
                    tor = ts[0]
                    for mode in ('inside', 'outside'):
                        h0 = hc.get_current_health()
                        t_end = time.monotonic() + 1.6
                        while time.monotonic() < t_end and u.SystemLibrary.is_valid(tor):
                            tl = tor.get_actor_location()
                            off = u.Vector(0, 0, 0) if mode == 'inside' else u.Vector(0, 330, 0)
                            state['player'].set_actor_location(u.Vector(tl.x + off.x, tl.y + off.y, state['player'].get_actor_location().z), False, True)
                            yield .02
                        tres.append([mode, round(h0 - hc.get_current_health(), 1), round(float(tor.get_editor_property('BaseDamage')), 2)])
                    break
                note('TORNADO ' + ident + ' ' + str(tres))
                state.setdefault('tor', {})[ident] = tres
            yield from watch(mob, ident, secs, used, ident)
            state['visits'].append({'boss': ident, 'attacks_p1': used})
            if os.environ.get('KILL_END') == '1' and u.SystemLibrary.is_valid(mob):   # 2026-12-04: mob death sounds
                try:
                    damage(mob, 1000000000.)
                except Exception as e:   # 2026-12-04: probe-spawned actor may not nativize -> use the world copy
                    note('kill direct failed ' + str(e)[:80])
                    for w in u.GameplayStatics.get_all_actors_of_class(state['world'], c):
                        damage(w, 1000000000.)
                end = time.monotonic() + 2.5
                while time.monotonic() < end:
                    if time.monotonic() - state.get('last_snd', 0.) >= 0.3:
                        state['last_snd'] = time.monotonic()
                        u.SystemLibrary.execute_console_command(state['world'], 'au.DumpActiveSounds')
                    yield .05
            if u.SystemLibrary.is_valid(mob):
                mob.destroy_actor()
            yield .3
        return
    for _ in range(600):   # 2026-12-06: the layout can still be empty right after the host is ready -> wait (was: 0 visits)
        layout = r.get_layout()
        rooms = [(coord(x.coord), r.get_room_definition_at(x.coord)) for x in layout.rooms if x.distance == 1]
        if rooms:
            break
        yield .05
    note('rooms ' + str([str(rm.get_editor_property('VariantId')) for _, rm in rooms]))   # 2026-12-06 diagnose empty visits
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
        note('BGM room ' + (lambda m: m.get_name() if m else 'None')(u.ARMusicLibrary.get_requested_music(state['world'])))
        if boss is None:
            note(ident + ' NO BOSS')
            continue
        note(ident + ' fight start')
        yield .6
        note('BGM ' + (lambda m: m.get_name() if m else 'None')(u.ARMusicLibrary.get_requested_music(state['world'])))
        state['cur_room'] = ident
        used = []
        if 'Arthur' in ident and os.environ.get('WHIRL_TEST') == '1':   # 2026-12-06 '아서 회전배기 데미지가 안 입는 거 같고'
            import re
            wt = state.setdefault('whirl', [])
            atk = [a for a in boss.get_editor_property('Attacks') if '"Backstab"' in a.export_text()][0]
            hc = state['player'].get_health_component()
            for rnd in range(3):
                for _ in range(200):   # wait until the boss is between attacks
                    if boss.get_editor_property('CurrentAttackIndex') < 0:
                        break
                    yield .05
                hc.restore_health(hc.get_max_health(), u.ARSourceInfo())
                if rnd == 0:   # the damage function alone, player 1.5 m away
                    pl = boss.get_actor_location() + u.Vector(150, 0, 0)
                    state['player'].set_actor_location(pl, False, True)
                    yield .1
                    h0 = hc.get_current_health()
                    boss.call_method('DamageCircleAt', (atk, boss.get_actor_location(), 280.0))
                    yield .1
                    wt.append(['direct DamageCircleAt', round(h0 - hc.get_current_health(), 1), round(boss.get_distance_to(state['player']))])
                    hc.restore_health(hc.get_max_health(), u.ARSourceInfo())
                boss.call_method('CastWhirl', (atk,))
                t0 = time.monotonic()
                last = hc.get_current_health()
                while time.monotonic() - t0 < 6.0:
                    state['player'].set_actor_location(boss.get_actor_location() + u.Vector(150, 0, 0), False, True)
                    cur = hc.get_current_health()
                    if cur < last:
                        wt.append([rnd, round(time.monotonic() - t0, 2), round(last - cur, 1), boss.get_editor_property('WhirlHit'),
                                   round(boss.get_distance_to(state['player']))])
                    if cur < hc.get_max_health() * 0.5:
                        hc.restore_health(hc.get_max_health(), u.ARSourceInfo())
                        cur = hc.get_current_health()
                    last = cur
                    yield .03
                wt.append([rnd, 'end WhirlHit', boss.get_editor_property('WhirlHit'), 'hp', round(hc.get_current_health(), 1)])
            note('whirl test ' + str(wt))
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
                visit.setdefault('core_kill_t', []).append(round(u.GameplayStatics.get_time_seconds(state['world']), 2))   # 2026-12-06 stun length
                gs = []   # 2026-12-04: core must be groggy (stunned, no attack) from the clear until the next wave spawns
                for k in range(int(os.environ.get('CORE_GS_N', '10'))):
                    for _k in range(5):   # 2026-12-04: wave-clear crack / final collapse sounds
                        if os.environ.get('SND_DUMP') == '1':
                            u.SystemLibrary.execute_console_command(state['world'], 'au.DumpActiveSounds')
                        if os.environ.get('CORE_FB') == '1':   # 2026-12-06 stun dim / awaken art: shown flipbook every 0.1 s
                            spc = boss.get_editor_property('Sprite')
                            fbn = spc.get_flipbook().get_name() if spc and spc.get_flipbook() else None
                            visit.setdefault('core_fb', []).append([wave, round(u.GameplayStatics.get_time_seconds(state['world']), 2), fbn,
                                                                    round(spc.get_playback_position(), 2) if spc else None])
                            if os.environ.get('CORE_FB_HIT') == '1' and k == 4 and _k == 0:   # a player hit in the middle of the stun
                                rq = u.ARCombatDamageRequest()
                                for kk, vv in {'Attacker': state['player'], 'Target': boss, 'BaseDamage': 10.0}.items():
                                    rq.set_editor_property(kk, vv)
                                u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], rq)
                                visit.setdefault('core_fb', []).append([wave, 'HIT'])
                        yield .1
                    gs.append([bool(boss.get_stagger_component().is_groggy_depleted()), int(boss.get_editor_property('CurrentAttackIndex'))]
                              + ([round(u.GameplayStatics.get_time_seconds(state['world']), 2), round(boss.get_editor_property('GroggyStunTime'), 2)] if os.environ.get('CORE_GS_T') == '1' else []))
                visit.setdefault('core_groggy_after_clear', []).append(gs)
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
                if os.environ.get('SND_DUMP') == '1' and time.monotonic() - state.get('last_snd', 0.) >= 0.3:
                    state['last_snd'] = time.monotonic()
                    u.SystemLibrary.execute_console_command(state['world'], 'au.DumpActiveSounds')
                yield .05
            visit['groggy_anims'] = seq
            visit['groggy_now'] = round(sc.get_current_groggy(), 1)
        if os.environ.get('KILL_END') == '1' and u.SystemLibrary.is_valid(boss):   # 2026-12-04: death / landing sounds
            damage(boss, 1000000000.)
            end = time.monotonic() + 4.0
            while time.monotonic() < end:
                if time.monotonic() - state.get('last_snd', 0.) >= 0.3:
                    state['last_snd'] = time.monotonic()
                    u.SystemLibrary.execute_console_command(state['world'], 'au.DumpActiveSounds')
                yield .05
            visit['killed_end'] = (not u.SystemLibrary.is_valid(boss)) or boss.get_health_component().is_dead()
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
            if os.environ.get('P2_SIDE'):   # 2026-12-06f: player on one side before the transform (facing / mirror check)
                bl = boss.get_actor_location()
                state['player'].set_actor_location(bl + u.Vector(*[float(v) for v in (os.environ['P2_SIDE'] + ',0').split(',')[:2]], 0.), False, True)
                for _ in range(10):
                    yield 0
                note(f"P2_SIDE {os.environ['P2_SIDE']} bFacingRight {boss.get_editor_property('bFacingRight')} fb {boss.get_editor_property('Sprite').get_flipbook().get_name()}")
            damage(boss, max(1.0, hc.get_current_health() - mx * 0.45) if hasattr(hc, 'get_current_health') else mx * 0.55)
            note('Arthur damaged to 45 %')
            if os.environ.get('P2_FB') == '1':   # 2026-12-06 '2페이즈 전환 연출 … 그림이 끊기거나 튐': body flipbook every frame
                gt = lambda: u.GameplayStatics.get_time_seconds(state['world'])
                t0, seg, sp = gt(), [], boss.get_editor_property('Sprite')
                state['p2hit_t'] = -1
                while gt() - t0 < 9.0:
                    fb = sp.get_flipbook()
                    nm = fb.get_name() if fb else 'None'
                    pos = sp.get_playback_position()
                    vis = sp.is_visible()
                    tt = round(gt() - t0, 3)
                    if os.environ.get('P2_HIT') == '1' and tt - state.get('p2hit_t', -1) >= 0.3:   # player keeps hitting during the transform
                        state['p2hit_t'] = tt
                        damage(boss, 1.0)
                    scx = round(sp.get_editor_property('relative_scale3d').x, 2)
                    if not seg or seg[-1][1] != nm or pos + 1e-3 < seg[-1][3] or seg[-1][5] != vis or seg[-1][7] != scx:
                        seg.append([tt, nm, round(pos, 3), round(pos, 3), tt, vis, round(fb.get_total_duration(), 3) if fb else 0, scx])
                    else:
                        seg[-1][3], seg[-1][4] = round(pos, 3), tt
                    yield 0
                visit['p2_fb'] = seg
                note('p2 fb segments ' + str(len(seg)))
            yield .5
            note('BGM after phase2 ' + (lambda m: m.get_name() if m else 'None')(u.ARMusicLibrary.get_requested_music(state['world'])))
            if os.environ.get('AURA_SHOTS') == '1':   # 2026-12-03: transform aura / knock wave screenshots + live FX flipbooks
                pl = state['player']
                pl.set_actor_location(boss.get_actor_location() + u.Vector(0, 300, 0), False, True)
                gt = lambda: u.GameplayStatics.get_time_seconds(state['world'])
                t0 = gt()
                marks = [0.4, 1.2, 2.6, 3.6, 3.9, 4.0, 4.1, 4.25, 4.45, 5.5, 7.2]
                fxs, seen = [], {}
                lfx = u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyLoopFX.BP_EnemyLoopFX_C')
                end_wall = time.monotonic() + 60
                while gt() - t0 < 8.0 and time.monotonic() < end_wall:
                    el = gt() - t0
                    names = []
                    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], lfx):
                        for c in a.get_components_by_class(u.PaperFlipbookComponent):
                            fb = c.get_flipbook()
                            if fb:
                                names.append(fb.get_name().replace('FB_Arthur_P2_', ''))
                    for nm in names:
                        seen.setdefault(nm, round(el, 2))
                    if marks and el >= marks[0]:
                        shot(f'aura_{marks.pop(0):.2f}')
                        fxs.append(f'{el:.2f}s ' + ','.join(sorted(names)))
                    yield .0
                fxs.append('first seen: ' + str(seen))
                pc = state['player'].get_actor_location()
                fxs.append(f'player dist after {(pc - boss.get_actor_location()).length():.0f}')
                visit['aura_fx'] = fxs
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
            if os.environ.get('GROGGY_CHECK2') == '1' and u.SystemLibrary.is_valid(boss):   # 2026-12-04: phase-2 (winged) groggy sound
                sc = boss.get_component_by_class(u.ARStaggerComponent)
                sc.reset_groggy_gauge(1.0)
                rq = u.ARCombatDamageRequest()
                for k, v in {'Attacker': state['player'], 'Target': boss, 'BaseDamage': 20.0, 'bGuaranteedHit': True,
                             'bApplyEvasion': False, 'bCanCrit': False, 'bApplyGroggyDamage': True}.items():
                    rq.set_editor_property(k, v)
                u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], rq)
                end = time.monotonic() + 4.0
                while time.monotonic() < end:
                    u.SystemLibrary.execute_console_command(state['world'], 'au.DumpActiveSounds')
                    yield .1
                visit['groggy2_now'] = round(sc.get_current_groggy(), 1)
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
        note('BGM after death ' + (lambda m: m.get_name() if m else 'None')(u.ARMusicLibrary.get_requested_music(state['world'])))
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
    u.log_warning('[Soak] finish ok=%s err=%s log=%d visits=%d stack=%s' % (ok, (err or '')[:300], len(state.get('log', [])), len(state.get('visits', [])),
                  ' / '.join(traceback.format_stack(limit=6)).replace(chr(10), ' ')[:900]))   # 2026-12-06 diagnose early ends
    (OUT / 'report.json').write_text(json.dumps({'success': ok, 'hb': state.get('hb', {}), 'timeline': state.get('timeline', {}), 'move': state.get('move', {}), 'leap': state.get('leap', {}), 'move_err': state.get('move_err'), 'burst': state.get('burst', {}), 'dmg_total': state.get('dmg_total', {}), 'player_base_max': state.get('player_base_max'), 'error': err, 'visits': state['visits'], 'log': state['log'],
                                                 'projectiles': state['proj'], 'fx': state.get('fx', {}), 'frames': state.get('frames', {}), 'perf': state.get('perf', {}), 'perf_err': state.get('perf_err'), 'rainpos': state.get('rainpos', {}), 'rainpos_err': state.get('rainpos_err'), 'enemy_z': state.get('enemy_z', {}), 'swords': state.get('swords', {}), 'anim': state.get('anim', {}), 'anim_err': state.get('anim_err'), 'tele': state.get('tele', {}), 'tele_noart': state.get('tele_noart', []), 'drops': state.get('drops', []), 'whirl': state.get('whirl', []), 'dmglog': state.get('dmglog', []), 'dmglog_err': state.get('dmglog_err'), 'wolfchk': {k: v for k, v in state.get('wolfchk', {}).items() if k != 'seen'}, 'wolfchk_err': state.get('wolfchk_err'), 'beamfb': state.get('beamfb', {}), 'bfb_err': state.get('bfb_err'), 'water': state.get('water', []), 'water_err': state.get('water_err'), 'tele_err': state.get('tele_err')},
                                                ensure_ascii=False, indent=2), encoding='utf-8')
    LEVEL.editor_request_end_play()


GPU_PROFILE = os.environ.get('GPU_PROFILE') == '1'   # 2026-12-15: ProfileGPU on slow frames (core room GPU-bound check)
PERF_CLASSES = os.environ.get('PERF_CLASSES') == '1'   # 2026-12-15 lag check: peak live actors per class + slow frames' census


def perf_classes(dt):
    """Every 30 frames (and on every frame > 50 ms) count live actors per class; keep the per-room peak and the census of slow frames."""
    pc = state.setdefault('perf', {}).setdefault(state['cur_room'], {'peak': {}, 'slow': [], 'k': 0, 'total_peak': 0})
    pc['k'] += 1
    if pc['k'] % 30 and dt <= 0.05:
        return
    cnt = {}
    for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.Actor):
        n = a.get_class().get_name()
        cnt[n] = cnt.get(n, 0) + 1
    tot = sum(cnt.values())
    pc['total_peak'] = max(pc['total_peak'], tot)
    for n, c in cnt.items():
        pc['peak'][n] = max(pc['peak'].get(n, 0), c)
    if GPU_PROFILE and dt > 0.1 and state.get('gpu_n', 0) < 4 and time.monotonic() - state.get('gpu_t', 0) > 3:
        state['gpu_n'] = state.get('gpu_n', 0) + 1
        state['gpu_t'] = time.monotonic()
        u.log_warning('[Soak] PROFILEGPU %d at %.2f' % (state['gpu_n'], time.monotonic() - state.get('t0', 0)))
        u.SystemLibrary.execute_console_command(state['world'], 'ProfileGPU')
    if dt > 0.05 and len(pc['slow']) < 60:
        boss = [a for a in u.GameplayStatics.get_all_actors_of_class(state['world'], u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase.BP_BossBase_C'))]
        pc['slow'].append({'t': round(time.monotonic() - state.get('t0', 0), 2), 'ms': round(dt * 1000, 1), 'total': tot,
                           'aid': _aid(boss[0]) if boss else '', 'top': sorted(cnt.items(), key=lambda x: -x[1])[:8]})


RAIN_POS = os.environ.get('RAIN_POS') == '1'   # 2026-12-15: are Arthur's planted swords inside the room (relic N205 teleports onto them)?


def rain_pos():
    """Every 20 frames: each planted rain sword vs the room (GetRoomCenter + RoomHalfX/Y) and whether a player capsule
    placed on the sword overlaps world-static walls or has no floor under it."""
    rp = state.setdefault('rainpos', {'n': 0, 'samples': 0, 'out_half': 0, 'wall': 0, 'nofloor': 0, 'max_over_x': -1e9, 'max_over_y': -1e9, 'ex': []})
    rp['n'] += 1
    if rp['n'] % 20:
        return
    w = state['world']
    rc = state.setdefault('rpc', u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurRainSword.BP_ArthurRainSword_C'))
    ac = state.setdefault('apc', u.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.BP_Boss_Arthur_C'))
    bosses = u.GameplayStatics.get_all_actors_of_class(w, ac)
    if not bosses:
        return
    boss = bosses[0]
    if 'rp_center' not in state:
        c = boss.call_method('GetRoomCenter', (boss.get_actor_location(),))
        state['rp_center'] = c[0] if isinstance(c, tuple) else c
        state['rp_half'] = (boss.get_editor_property('RoomHalfX'), boss.get_editor_property('RoomHalfY'))
        rp['center'] = [round(state['rp_center'].x), round(state['rp_center'].y)]
        rp['half'] = list(state['rp_half'])
    c, (hx, hy) = state['rp_center'], state['rp_half']
    pl = state['player']
    cap = pl.get_component_by_class(u.CapsuleComponent)
    r, hh = cap.get_scaled_capsule_radius(), cap.get_scaled_capsule_half_height()
    z = pl.get_actor_location().z
    for a in u.GameplayStatics.get_all_actors_of_class(w, rc):
        if a.get_health_component().is_dead():
            continue
        loc = a.get_actor_location()
        st = ('col' if a.get_actor_enable_collision() else 'nocol') + ('/hid' if a.get_editor_property('bHidden') else '')
        rp.setdefault('states', {})[st] = rp.setdefault('states', {}).get(st, 0) + 1
        rp.setdefault('xs', []).append(round(loc.x - c.x)) if len(rp.get('xs', [])) < 400 else None
        rp.setdefault('ys', []).append(round(loc.y - c.y)) if len(rp.get('ys', [])) < 400 else None
        dx, dy = abs(loc.x - c.x) - hx, abs(loc.y - c.y) - hy
        rp['samples'] += 1
        rp['max_over_x'] = max(rp['max_over_x'], round(dx, 1))
        rp['max_over_y'] = max(rp['max_over_y'], round(dy, 1))
        p = u.Vector(loc.x, loc.y, z)
        hits = u.SystemLibrary.capsule_overlap_actors(w, p, r, hh, [u.ObjectTypeQuery.OBJECT_TYPE_QUERY1], None, [pl, a])
        walls = [h.get_name() for h in (hits or []) if h.get_class().get_name() not in ('BP_ArthurRainSword_C',)]
        fl = u.SystemLibrary.line_trace_single(w, p, p - u.Vector(0, 0, 400), u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pl, a],
                                               u.DrawDebugTrace.NONE, True)
        floor = bool(fl) and (fl.to_tuple()[0] if hasattr(fl, 'to_tuple') else True)
        out = dx > -r or dy > -r
        rp['out_half'] += out
        rp['wall'] += bool(walls)
        rp['nofloor'] += not floor
        if (out or walls or not floor) and len(rp['ex']) < 25:
            rp['ex'].append({'name': a.get_name(), 'st': st, 'dx': round(dx), 'dy': round(dy), 'z': round(loc.z - z), 'walls': walls[:3], 'floor': floor})


def tick(dt):
    if RAIN_POS and state.get('phase') == 'running' and state.get('world') and state.get('cur_room'):
        try:
            rain_pos()
        except Exception as ex:
            state.setdefault('rainpos_err', traceback.format_exc()[-600:])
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
    if PERF_CLASSES and state.get('phase') == 'running' and state.get('world') and state.get('cur_room'):
        try:
            perf_classes(dt)
        except Exception as ex:
            state.setdefault('perf_err', str(ex))
    if WATER and state.get('phase') == 'running' and state.get('world') and state.get('cur_room'):
        try:
            water_check()
        except Exception as ex:
            if 'water_err' not in state:
                state['water_err'] = str(ex)
    if TELE and state.get('phase') == 'running' and state.get('world') and state.get('cur_room'):
        try:
            tele_audit()
        except Exception as ex:
            if 'tele_err' not in state:
                state['tele_err'] = traceback.format_exc()
                note('tele audit error ' + str(ex))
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
