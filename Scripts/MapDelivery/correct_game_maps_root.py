"""Correct this task's /Game/MAPS copy into the existing /Game/Game/Maps tree.

Use Unreal rename/consolidation/reference APIs, never filesystem asset moves.
The original /Game/Map and original level remain untouched.
"""
import hashlib,json,traceback
from pathlib import Path
import unreal

OUT=Path(unreal.Paths.project_saved_dir())/'MapMovement_20261027'
E=unreal.EditorAssetLibrary
ROOT='/Game/Game/Maps'
tools=unreal.AssetToolsHelpers.get_asset_tools()
registry=unreal.AssetRegistryHelpers.get_asset_registry()
report={'mapping':{},'consolidated':[],'renamed':[]}

def destination(source):
    relative=source.removeprefix('/Game/MAPS/')
    if relative=='LevelTestXY':relative='Main/'+relative
    elif relative in ['BP_RoomBase','BP_RoomBase_XY','NewPaperTileMap']:relative='Rooms/'+relative
    elif relative in ['BP_RoomManager','E_Direction','E_RoomType']:relative='System/'+relative
    elif relative.startswith('Door/'):relative='Rooms/'+relative
    return ROOT+'/'+relative

def receipt():
    (OUT/'root_correction.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def normalise(text):
    for old,new in sorted(object_paths.items(),key=lambda pair:-len(pair[0])):text=text.replace(old,new)
    return text

try:
    workspace=json.loads((OUT/'workspace_creation.json').read_text(encoding='utf8'))
    sources=set(workspace['mapping'].values())|{'/Game/MAPS/LevelTestXY'}
    assert len(sources)==141,'Only this task\'s known copied set may be relocated'
    report['mapping']={source:destination(source) for source in sorted(sources)}
    prior=json.loads((OUT/'root_correction.json').read_text(encoding='utf8')) if (OUT/'root_correction.json').exists() else {}
    resuming=prior.get('mapping')==report['mapping']
    existing={workspace['mapping'][old]:old for old in workspace['mapping'] if old.startswith(ROOT+'/')}
    assert len(existing)==16 and all(report['mapping'][source]==target for source,target in existing.items())
    object_paths={}
    for old,new in report['mapping'].items():
        object_paths[old+'.'+old.rsplit('/',1)[1]]=new+'.'+new.rsplit('/',1)[1]
        object_paths[old+'.'+old.rsplit('/',1)[1]+'_C']=new+'.'+new.rsplit('/',1)[1]+'_C'
    for old,copy in workspace['mapping'].items():
        if not old.startswith('/Game/Map/'):continue
        new=report['mapping'][copy]
        object_paths[old+'.'+old.rsplit('/',1)[1]]=new+'.'+new.rsplit('/',1)[1]
        object_paths[old+'.'+old.rsplit('/',1)[1]+'_C']=new+'.'+new.rsplit('/',1)[1]+'_C'
    # Preflight every destination before any consolidation or rename.
    for source,target in report['mapping'].items():
        if E.does_asset_exist(target) and source not in existing:
            if not E.does_asset_exist(source):
                assert resuming,'Unexpected destination collision: '+target
                continue
            data=E.find_asset_data(source)
            redirected=E.does_asset_exist(source) and unreal.load_asset(source).get_path_name()==unreal.load_asset(target).get_path_name()
            assert str(data.asset_class_path.asset_name)=='ObjectRedirector' or (resuming and (redirected or not E.does_asset_exist(source) or source=='/Game/MAPS/LevelTestXY')),'Unexpected destination collision: '+target
        assert E.does_asset_exist(source) or E.does_asset_exist(target),source
    # Existing DA values must match the copied DA, apart from the intended paths.
    report['equivalent_data_assets']=[]
    for source,target in existing.items():
        original=unreal.load_asset(target);copy=unreal.load_asset(source) if E.does_asset_exist(source) else None
        if isinstance(original,unreal.DataAsset) and copy and copy.get_path_name().startswith('/Game/MAPS/'):
            a=[normalise(str(x)) for x in unreal.ARMapAuthoringLibrary.describe_properties(original)]
            b=[normalise(str(x)) for x in unreal.ARMapAuthoringLibrary.describe_properties(copy)]
            assert a==b,'Existing DA has different settings: '+target+' '+str([(x,y) for x,y in zip(a,b) if x!=y])[:1800]
            report['equivalent_data_assets'].append(target)
    receipt()
    # Retain original DA/layout/travel assets. Only the copies made by this task
    # are consolidated; originals are never deleted or overwritten by a copy.
    for source,target in sorted(existing.items(),key=lambda pair:('Data/Floors' in pair[0],pair[0])):
        if not E.does_asset_exist(source):continue
        data=E.find_asset_data(source)
        if str(data.asset_class_path.asset_name)=='ObjectRedirector':continue
        if unreal.load_asset(source).get_path_name()==unreal.load_asset(target).get_path_name():continue
        assert E.consolidate_assets(unreal.load_asset(target),[unreal.load_asset(source)]),source
        report['consolidated'].append(source);receipt()
    renames=[]
    for source,target in report['mapping'].items():
        if source=='/Game/MAPS/LevelTestXY':continue
        if E.does_asset_exist(target):continue
        asset=unreal.load_asset(source);assert asset and asset.get_path_name().startswith('/Game/MAPS/')
        folder,name=target.rsplit('/',1)
        renames.append(unreal.AssetRenameData(asset=asset,new_package_path=folder,new_name=name))
    if renames:assert tools.rename_assets(renames),'Unreal asset rename failed'
    # Save As is the supported level operation. The editor's native recent-level
    # CDO can hold this temporary world, making unattended batch Rename cancel.
    level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not E.does_asset_exist(ROOT+'/Main/LevelTestXY'):
        assert level.load_level('/Game/MAPS/LevelTestXY')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        assert unreal.EditorLoadingAndSavingUtils.save_map(world,ROOT+'/Main/LevelTestXY')
        assert level.load_level('/Engine/Maps/Entry')
    registry.scan_paths_synchronous(['/Game/MAPS',ROOT],True)
    if E.does_asset_exist('/Game/MAPS/LevelTestXY'):
        old_world=unreal.load_asset('/Game/MAPS/LevelTestXY')
        if old_world.get_path_name().startswith('/Game/MAPS/LevelTestXY.'):
            assert E.does_asset_exist(ROOT+'/Main/LevelTestXY'),'New level must exist before cleanup'
            assert E.delete_loaded_asset(old_world) # Only this task's replaced level.
    report['renamed']=[x for x in report['mapping'] if x not in existing];receipt()
    assets=[unreal.load_asset(path) for path in report['mapping'].values()]
    assert all(assets)
    assert unreal.ARMapAuthoringLibrary.relink_game_map_soft_references(assets,object_paths)
    # Reused travel BPs also hold hard art references in their class defaults.
    # Preserve the exact selected frames/order, changing only their asset paths.
    for name in ['Checkpoint','NextFloor']:
        bp=unreal.load_asset(ROOT+'/System/BP_Travel_'+name)
        cdo=unreal.get_default_object(unreal.BlueprintEditorLibrary.generated_class(bp))
        def remap_art(asset):
            if not asset:return asset
            path=asset.get_path_name()
            return unreal.load_asset(object_paths[path]) if path in object_paths else asset
        cdo.set_editor_property('Idle',remap_art(cdo.get_editor_property('Idle')))
        cdo.set_editor_property('PromptFrames',[remap_art(asset) for asset in cdo.get_editor_property('PromptFrames')])
        unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    assert E.save_directory(ROOT,False,True)
    assert unreal.ARMapAuthoringLibrary.fix_map_workspace_redirectors()
    assert E.save_directory(ROOT,False,True)
    registry.scan_paths_synchronous([ROOT,'/Game/MAPS'],True)
    report['old_root_remaining']=list(E.list_assets('/Game/MAPS',True,False))
    assert not report['old_root_remaining'],'A copied asset/redirector still occupies the wrong root'
    options=unreal.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True)
    report['old_dependencies']=[]
    for path in report['mapping'].values():
        for dep in registry.get_dependencies(path,options) or []:
            if str(dep).startswith(('/Game/MAPS/','/Game/Map/')):report['old_dependencies'].append([path,str(dep)])
    assert not report['old_dependencies'],str(report['old_dependencies'])
    # Check the legacy folders/level against the pre-work backup. The16 current
    # Game/Maps assets intentionally have their soft class references corrected.
    backup=json.loads((OUT/'backup.json').read_text(encoding='utf8'))
    manifest=json.loads((Path(backup['root'])/'manifest.json').read_text(encoding='utf8'))
    project=Path(unreal.Paths.project_dir())
    immutable=[rel for rel in manifest if rel.startswith(('Content/Map/','Content/__ExternalActors__/','Content/__ExternalObjects__/')) or rel=='Content/LevelTestXY.umap']
    assert all(hashlib.sha256((project/rel).read_bytes()).hexdigest()==manifest[rel] for rel in immutable),'Legacy assets changed'
    report.update(success=True,legacy_unchanged=len(immutable),level=ROOT+'/Main/LevelTestXY')
    unreal.log('GAME_MAPS_ROOT_OK '+str(len(report['mapping'])))
except Exception:
    report.update(success=False,error=traceback.format_exc());unreal.log_error(report['error'])
finally:
    receipt();unreal.SystemLibrary.quit_editor()
