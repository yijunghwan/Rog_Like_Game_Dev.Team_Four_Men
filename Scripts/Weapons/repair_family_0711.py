"""Fix issues caught in rendered PIE; no new gameplay object/native code."""
import unreal as u,sys,json,re
from pathlib import Path
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons'))
from patch_family_0711 import a,OUT,ed,node,cfg,raw,prefix,wirecfg

def run():
 # Only AAA1S sets Burn=true. Its impact and field must refresh the same DOT spec.
 wirecfg('Attack','PerformHit','K2Node_MakeStruct_2','SpellPowerCoefficient','AAA장판주문계수')
 # Tail arrays were shifted left by each stage's authored starting time. All children
 # share the parent timeline; restore absolute frame indices, including blank waiting frames.
 bp=a.bp('Attack');cdo=u.get_default_object(a.cls('Attack'));rows=[]
 for i in range(12):
  old=list(cdo.get_editor_property('PixelKnightFrames'+str(i)));full=[None]*172
  for sprite in old:
   if not sprite:continue
   index=int(sprite.get_name().rsplit('_',1)[1]);a.need(0<=index<172,'Royal source index');full[index]=sprite
  a.need(any(full),'Tail sprites '+str(i));cdo.set_editor_property('PixelKnightFrames'+str(i),full)
  rows.append(dict(knight=i,first_visible=next(j for j,v in enumerate(full) if v),old_first=next((j for j,v in enumerate(old) if v),None),samples=len(full)))
 # Do not recreate hidden memory if unregistration happens after the player's death.
 if not (OUT/'repair-patch.json').exists():
  def death_guard(g):
   g.branch(g.valid(g.owner()));health=a.V(g.api('ARBaseCharacter.GetHealthComponent',self=g.owner()));dead=a.V(g.api('ARHealthComponent.IsDead',self=health))
   no=g.branch(dead);g.method('Runtime','계승기억삭제');g.result();g.at(no)
  prefix('Runtime','계승기억저장',death_guard)
 for role in ['Runtime','Attack']:a.compile_bp(a.bp(role));a.save(a.bp(role))
 for w in ['Caliburn','SealedCaliburn']:
  b=u.load_asset('/Game/Game/Objects/Items/Weapons/'+w+'/RunTime/BP_'+w+'_W');a.compile_bp(b);a.save(b)
 (OUT/'repair-patch.json').write_text(json.dumps(dict(success=True,tails=rows,dot='All AAA1S refresh paths use DA 0.1M'),ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':run()
