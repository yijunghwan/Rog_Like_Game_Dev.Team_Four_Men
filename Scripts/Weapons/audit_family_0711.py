"""Read back final saved family settings, descriptions, skill costs and bindings."""
import unreal as u,sys,json
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons'))
from patch_family_0711 import a,OUT,ROOT,VALUES,ed
from finalize_family_0711_settings import LINKS
report={'success':True,'weapons':{},'bindings':[]}
names=list(VALUES)+[row[4] for row in LINKS]
for w in ['SealedCaliburn','Caliburn','Excalibur']:
 da=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w);balance=u.load_asset(ROOT+'/'+w+'/DA/DA_'+w+'_Balance')
 skills=[]
 for s in da.get_editor_property('SkillDefinitions'):
  skills.append({k:str(s.get_editor_property(k)) for k in ['SkillId','SkillDescription','BaseCooldown','MinimumCooldown','ResourceCost','bShowOnHUD']})
 report['weapons'][w]=dict(settings={n:balance.get_editor_property(n) for n in names},short=str(da.get_editor_property('ShortDescription')),detailed=str(da.get_editor_property('DetailedDescription')),stats=str(da.get_editor_property('DefaultStatModifiers')),skills=skills,displays=str(da.get_editor_property('UIStateDisplayDefinitions')))
for role,fn,n,p,name,v in LINKS:
 from patch_family_0711 import node
 links=node(role,fn,n).find_input_pin(p).list_connected_pins()
 a.need(len(links)==1,'One config binding '+name)
 report['bindings'].append(dict(name=name,role=role,function=fn,input=p,output=str(links[0].get_pin_name())))
(OUT/'final-readback.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
u.log('PATCH0711_FINAL_READBACK_OK')
