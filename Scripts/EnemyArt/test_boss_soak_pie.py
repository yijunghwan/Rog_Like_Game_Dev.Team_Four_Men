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
state = dict(phase='waiting', busy=False, log=[], visits=[], shot=0, last_shot=0.)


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
    cur = coord(runtime().get_context().room_key.coord)
    d = target[0] - cur[0], target[1] - cur[1]
    di = [(0, 1), (0, -1), (-1, 0), (1, 0)].index(d)
    res = runtime().request_adjacent_room(runtime().get_context().room_instance_id, di)
    assert res.accepted, 'room request ' + str(target)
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
    # the player stays a valid combat target (damage on) and is healed back every tick of the watch loop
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
        used = []
        yield from watch(boss, ident, SOAK, used, ident)
        visit = {'boss': ident, 'attacks_p1': list(used)}
        if 'Arthur' in ident and u.SystemLibrary.is_valid(boss):
            hc = boss.get_health_component()
            mx = hc.get_max_health() if hasattr(hc, 'get_max_health') else 10000
            damage(boss, max(1.0, hc.get_current_health() - mx * 0.45) if hasattr(hc, 'get_current_health') else mx * 0.55)
            note('Arthur damaged to 45 %')
            used2 = []
            yield from watch(boss, ident, 9.0 + SOAK2, used2, ident + '_P2')
            visit['attacks_p2'] = used2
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
        yield from move((0, 0))


def finish(ok, err=None):
    state['phase'] = 'ending'
    (OUT / 'report.json').write_text(json.dumps({'success': ok, 'error': err, 'visits': state['visits'], 'log': state['log']},
                                                ensure_ascii=False, indent=2), encoding='utf-8')
    LEVEL.editor_request_end_play()


def tick(dt):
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
