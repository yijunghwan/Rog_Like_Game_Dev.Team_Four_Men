"""Run fresh-process saved-asset/PIE integration checks without saving test state."""
import pathlib,subprocess,json,sys,time
P=pathlib.Path(__file__).resolve().parents[2];O=P/'Saved/Integration034';O.mkdir(parents=True,exist_ok=True)
ENGINE=pathlib.Path('C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64')
fixture=P/'Saved/LocalPatch_0_3_3_3/patch.json'
policy=json.loads((P/'Scripts/Integration/player0333-layers.json').read_text(encoding='utf-8'))
if fixture.exists():assert json.loads(fixture.read_text(encoding='utf-8'))['layerRoles']==policy['layerRoles'],'Unexpected display fixture'
else:
 fixture.parent.mkdir(parents=True,exist_ok=True);fixture.write_text(json.dumps(policy,ensure_ascii=False,indent=2),encoding='utf-8')
steps=[
 ('facility_reload','Scripts/MapDelivery/verify_facility_presentation.py',True,False,[], 'Saved/FacilityPresentation_20261024/reload.json'),
 ('player_actions','Scripts/Player/test_player_weapon_actions.py',False,False,['-CheckDepth0333'],'Saved/LocalPatch_0_3_3_3/actions_pie.json'),
 ('map_rooms','Scripts/MapDelivery/test_map_tile100_pie.py',False,False,[], 'Saved/MapRooms_20261024/pie.json'),
 ('facility_pie','Scripts/MapDelivery/test_facility_presentation_pie.py',False,True,[], 'Saved/FacilityPresentation_20261024/pie_gpu.json'),
 ('relic_vfx','Scripts/Relics/test_relic_vfx_density_pie.py',False,True,[], 'Saved/Relics/density32_20261016/pilot_pie.json'),
 ('player_gpu','Scripts/Player/test_local_0333.py',False,True,['-DepthCapture'],'Saved/LocalPatch_0_3_3_3/pie_gpu.json')]
selected=set(sys.argv[1:]);results=[]
for name,script,commandlet,gpu,extra,report in steps:
 if selected and name not in selected:continue
 print('\n'.join((P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:6]),flush=True)
 f=P/report;f.parent.mkdir(parents=True,exist_ok=True);assert not f.exists(),'Preserve previous result: '+str(f)
 args=[str(ENGINE/('UnrealEditor-Cmd.exe' if commandlet else 'UnrealEditor.exe')),str(P/'Action_RogueLike.uproject')]
 if commandlet:args+=['-run=pythonscript','-script='+str(P/script)]
 else:args+=['/Engine/Maps/Entry','-ExecutePythonScript='+str(P/script)]
 args+=['-unattended','-nop4','-nosound','-nosplash','-abslog='+str(O/(name+'.log'))]+extra
 args+=['-RenderOffscreen'] if gpu else ['-NullRHI']
 si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=0
 started=time.monotonic();code=subprocess.call(args,startupinfo=si,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
 data=json.loads(f.read_text(encoding='utf-8-sig')) if f.exists() else None
 row={'name':name,'exitCode':code,'report':report,'success':bool(data and data.get('success')),'checks':len(data.get('checks',[])) if data else 0,'elapsedSeconds':round(time.monotonic()-started,2)};results.append(row)
 (O/('suite-'+('-'.join(sorted(selected)) or 'all')+'.json')).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(row,ensure_ascii=False),flush=True)
 assert row['success'] and code==0,row
