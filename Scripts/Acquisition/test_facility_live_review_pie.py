"""Saved original NPCs, real spatial button clicks. No map/asset saves."""
from pathlib import Path
import sys,json,unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Acquisition'))
import test_facility_services_pie as f
h=f.h
review=[]
def record(label,**data):
    review.append(dict(label=label,**data))
    (h.O/'NPCActualReview.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
def words():return [str(t.get_text()) for t in h.descendants(f.root()) if isinstance(t,unreal.TextBlock)]
def suite():
    p=h.state['player'];w=h.state['world'];r=h.state['runtime'];load=p.get_loadout_component()
    yield from f.settled()
    record('saved_map',floor=str(r.get_current_floor()),layout=str(r.get_layout()),npcs=[a.get_path_name() for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC)])
    sealed=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn')
    req=load.begin_loadout_acquisition(sealed);weapon,status=load.commit_loadout_acquisition(req.token)
    f.setstat(unreal.ARStatType.MONEY,5000)
    h.give(p,8821);h.give(p,8822,True)
    for kind in ('Shop','Evolution','Shrine'):
        a=f.spawn(kind);s=f.service(a)
        record(kind+'_settings',groups=len(s.get_editor_property('Settings').groups),kind=str(a.get_editor_property('Kind')),settings=str(s.get_editor_property('Settings')))
        yield from f.open_f(a)
        h.shot('NPCBefore_'+kind);yield .15
        before=f.money()
        if kind=='Evolution':
            name=str(load.get_loadout_inventory()[0].definition)
            yield from h.click(f.button('무료로 진화'))
            record('evolution_click',before=name,after=str(load.get_loadout_inventory()),used=s.get_record().used,words=words())
        elif kind=='Shrine':
            yield from f.close();f.hurt(40);yield .1;yield from f.open_f(a)
            beforehp=p.get_ui_manager_component().get_hud_snapshot().health.current
            yield from h.click(f.button('회복 ·'))
            record('heal_click',before=beforehp,after=p.get_ui_manager_component().get_hud_snapshot().health.current,moneybefore=before,moneyafter=f.money(),used=s.get_record().used,words=words())
        else:record('shop_open',offers=len(s.get_record().offers),words=words())
        h.shot('NPCBefore_'+kind+'_AfterClick');yield .15;yield from f.close()
h.suite=suite
