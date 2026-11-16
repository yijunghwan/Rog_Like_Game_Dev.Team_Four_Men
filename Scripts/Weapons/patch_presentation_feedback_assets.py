"""User feedback fixes only: approved footstep, supplied click, pause flags.
Does not regenerate weapon rules or overwrite the existing effect mappings.
"""
from pathlib import Path
import json,hashlib
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/PresentationFeedback_20261116';E=u.EditorAssetLibrary
source=P.parent/'디자인_시안/디자인_소리 시안/UI/버튼/기본_클릭/turning_pages-subtle-ui-button-click-606324.mp3'
assert source.exists()
task=u.AssetImportTask()
for k,v in dict(filename=str(source),destination_path='/Game/Game/Art/Shared/Audio',destination_name='SFX_UI_Click',automated=True,replace_existing=True,save=True).items():task.set_editor_property(k,v)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);click=u.load_asset('/Game/Game/Art/Shared/Audio/SFX_UI_Click');assert click
profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');sounds=profile.get_editor_property('sounds');new={}
step=u.load_asset('/Game/Game/Art/Characters/Player/Audio/SFX_P01_1');assert step
for key,spec in sounds.items():
 id=str(key).casefold()
 if id in ['p01-1','p01-2']:
  spec.set_editor_property('sound',step);spec.set_editor_property('volume',.16);spec.set_editor_property('pitch',1 if id=='p01-1' else .97);spec.set_editor_property('minimum_interval',.2)
 if id in ['w07a','w07b','w09a']:spec.set_editor_property('retain_handle',True)
 if id in ['r01a','r01b','r01c','r06','r07','p07','o07']:spec.set_editor_property('play_when_paused',True)
 new[key]=spec
spec=u.ARPresentationSound();spec.set_editor_property('sound',click);spec.set_editor_property('volume',.45);spec.set_editor_property('minimum_interval',.035);spec.set_editor_property('play_when_paused',True);new['UI.Click']=spec
profile.set_editor_property('sounds',new);assert E.save_loaded_asset(profile,False)
report=dict(click_source=str(source.relative_to(P.parent)),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),click_asset=click.get_path_name(),footsteps='P01-1 ElevenLabs supplied Foley; previous synthetic P01-2 no longer played',pause_audio=['R01a','R01b','R01c','R06','R07','P07','O07','UI.Click'])
(OUT/'audio-assets.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
