"""Run project-owned UE Python and preserve script results and the raw process exit separately."""
from pathlib import Path
import argparse,json,os,subprocess,sys
P=Path(__file__).resolve().parents[2]
A=argparse.ArgumentParser();A.add_argument('script');A.add_argument('--name',default='AssetImport');A.add_argument('--editor',action='store_true');A.add_argument('--render',action='store_true');A.add_argument('--width',type=int);A.add_argument('--height',type=int);A.add_argument('--camera-aspect',type=float)
A.add_argument('--map',dest='test_map');args=A.parse_args()
script=(P/args.script).resolve()
assert script.is_relative_to(P/'Scripts/Acquisition') and script.is_file()
assert args.name.replace('_','').replace('-','').isalnum()
context=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(exist_ok=True)
(O/(args.name+'-context.txt')).write_text('\n'.join(context),encoding='utf-8')
mode=['-ExecutePythonScript='+str(script),'-RenderOffscreen'] if args.editor else ['-run=pythonscript','-script='+str(script)]
cmd=['C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe',str(P/'Action_RogueLike.uproject')]+mode+[
     '-NullRHI','-unattended','-nosound','-nop4','-nosplash','-abslog='+str(O/(args.name+'.log'))]
if args.render:
    assert args.editor
    cmd.remove('-NullRHI');cmd+=['-windowed','-ResX=1280','-ResY=720','-ForceRes','-NoVSync']
env=dict(os.environ,AR_UI_RUN_NAME=args.name)
if args.test_map:
    assert args.test_map.startswith('/Game/') and '..' not in args.test_map
    env['AR_UI_TEST_MAP']=args.test_map
if args.width or args.height:
    assert args.render and args.width and args.height and args.width>=320 and args.height>=180
    env.update(AR_UI_TEST_WIDTH=str(args.width),AR_UI_TEST_HEIGHT=str(args.height))
if args.camera_aspect:env['AR_UI_TEST_CAMERA_ASPECT']=str(args.camera_aspect)
# A saved Designer probe must never reset a developer's layout to the initial recipe.
# Restore the exact original package only after the owned editor has exited.
probe_path=None;probe_bytes=None
if script.name=='test_designer_ui_pie.py' and env.get('AR_UI_ALLOW_ASSET_PROBE')=='1':
    probe_path=P/'Content/Game/UI/Designer/WBP_NPC_Shrine.uasset'
    probe_bytes=probe_path.read_bytes()
    (O/(args.name+'-shrine-before.uasset')).write_bytes(probe_bytes)
try:
    with (O/(args.name+'-stdout.log')).open('w',encoding='utf-8') as log:
        result=subprocess.run(cmd,cwd=P,stdout=log,stderr=subprocess.STDOUT,timeout=600,creationflags=subprocess.CREATE_NO_WINDOW,env=env)
finally:
    if probe_path is not None:
        if probe_path.read_bytes()!=probe_bytes:probe_path.write_bytes(probe_bytes)
        assert probe_path.read_bytes()==probe_bytes,'Designer probe restoration failed'
print('UE Python exit:',result.returncode,'log:',str(O/(args.name+'.log')))
if script.name in ('apply_ui_followup.py','apply_ui_tone_patch.py','test_passive_capacity_stat_pie.py','apply_ui_revision.py','test_ui_revision_pie.py','apply_compact_hud.py','test_compact_hud_pie.py','apply_stat_inventory.py','test_stat_inventory_pie.py'):
    receipt=O/(args.name+'-result.json')
    data=json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
    print('Scoped UI/stat script:',data.get('success',False),'checks:',len(data.get('checks',[])))
    if not data.get('success',False):sys.exit(1)
if script.name in ('capture_text_markup_guide_pie.py','inspect_release_061.py','inspect_designer_views.py','build_designer_views.py','test_designer_ui_pie.py','test_npc_common_refresh_pie.py','diagnose_npc_reflow_pie.py','test_npc_incremental_pie.py','apply_cursor_click.py','test_cursor_click_pie.py','diagnose_npc_open_frames.py','diagnose_npc_button_frames.py','apply_cursor_gem48.py','apply_cursor_v07.py','apply_sets_cursor.py','test_sets_cursor_pie.py','test_facility_dungeon_pie.py','test_facility_live_review_pie.py','test_facility_examples_pie.py','test_facility_services_pie.py','test_chest_opening_pie.py','test_map_marker_delete_pie.py','test_world_chests_pie.py','create_world_reward_chests.py','test_hud_content_fit_pie.py','inspect_release_060.py','test_hud_backdrop_pie.py','test_left_hud_cache_pie.py','publish_left_hud_phases.py','apply_left_hud.py','test_left_hud_pie.py','test_run_ui_pie.py','import_run_ui.py','connect_weapon_hud.py','inspect_weapon_ui.py','apply_approved_ui.py','test_approved_ui_pie.py','test_camera_ui_pie.py','apply_camera_ui.py','sample_weapon_preview_pie.py','apply_readability_ui.py','test_readability_ui_pie.py'):
    receipt=O/(args.name+'-result.json')
    data=json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
    execution={'script':args.script,'exit_code':result.returncode,'script_success':data.get('success',False),
               'checks':len(data.get('checks',[])),'result':str(receipt),'error':data.get('error')}
    (O/(args.name+'-execution.json')).write_text(json.dumps(execution,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Script checks:',execution['checks'],'success:',execution['script_success'],'report:',str(receipt))
    if not data.get('success',False):sys.exit(1)
sys.exit(result.returncode)
