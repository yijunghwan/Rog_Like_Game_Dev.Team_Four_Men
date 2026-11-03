"""Restrict the existing heat scalar to the blade's UV columns; preserve heat/rune/clip behavior."""
import hashlib,json,shutil,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/BladeHeat_20261030';OUT.mkdir(parents=True,exist_ok=True)
PATH='/Game/Game/Art/Items/Weapons/Excalibur/Materials/M_Excalibur_Blade';FILE=P/'Content/Game/Art/Items/Weapons/Excalibur/Materials/M_Excalibur_Blade.uasset'
M=unreal.MaterialEditingLibrary;R={'success':False}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def sha(q):return hashlib.sha256(q.read_bytes()).hexdigest()
def connected(mat):
    nodes=[];seen=set();pending=[M.get_material_property_input_node(mat,p) for p in [unreal.MaterialProperty.MP_EMISSIVE_COLOR,unreal.MaterialProperty.MP_OPACITY]]
    while pending:
        n=pending.pop()
        if not n or n.get_path_name() in seen:continue
        seen.add(n.get_path_name());nodes.append(n);pending.extend(M.get_inputs_for_material_expression(mat,n))
    return nodes
def make(mat,typ,**props):
    n=M.create_material_expression(mat,getattr(unreal,'MaterialExpression'+typ),0,0)
    for name,value in props.items():n.set_editor_property(name,value)
    return n
def wire(a,b,pin):
    if M.connect_material_expressions(a,'',b,pin):return
    names=list(M.get_material_expression_input_names(b))
    need(len(names)==1 and M.connect_material_expressions(a,'',b,str(names[0])),'Material wire '+pin+' '+str(names))
try:
    need(not(OUT/'patch.json').exists(),'Already attempted; inspect receipt')
    protected={str(q.relative_to(P)):sha(q) for root in ['Content','Source','Config','ArtSource'] for q in (P/root).rglob('*') if q.is_file() and q!=FILE}
    (OUT/'protected.json').write_text(json.dumps(protected,indent=2),encoding='utf8')
    dest=P.parent/'_Backups/BladeHeatGuard_20261030'/FILE.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():need(sha(dest)==sha(FILE),'Original backup must still match')
    else:shutil.copy2(FILE,dest)
    need(sha(dest)==sha(FILE),'Verified material backup')
    mat=unreal.load_asset(PATH);nodes=connected(mat)
    heat=[n for n in nodes if n.get_class().get_name()=='MaterialExpressionScalarParameter' and str(n.get_editor_property('parameter_name'))=='Heat'];need(len(heat)==1,'Unique connected heat scalar');heat=heat[0]
    consumers=[n for n in nodes if heat in M.get_inputs_for_material_expression(mat,n)];need(len(consumers)==1 and consumers[0].get_class().get_name()=='MaterialExpressionMultiply','Original heat-only consumer')
    consumer=consumers[0];inputs=list(M.get_inputs_for_material_expression(mat,consumer));need(inputs[0]==heat,'Heat is original A input')
    customs={n.get_name():str(n.get_editor_property('code')) for n in nodes if n.get_class().get_name()=='MaterialExpressionCustom'}
    opacity=M.get_material_property_input_node(mat,unreal.MaterialProperty.MP_OPACITY)
    uv=make(mat,'TextureCoordinate');x=make(mat,'ComponentMask',r=True,g=False,b=False,a=False);wire(uv,x,'Input')
    middle=make(mat,'Constant',r=.5);delta=make(mat,'Subtract');wire(x,delta,'A');wire(middle,delta,'B');absolute=make(mat,'Abs');wire(delta,absolute,'Input')
    width=make(mat,'Constant',r=5/32);inside=make(mat,'Subtract');wire(width,inside,'A');wire(absolute,inside,'B')
    gain=make(mat,'Constant',r=512);sharp=make(mat,'Multiply');wire(inside,sharp,'A');wire(gain,sharp,'B');gate=make(mat,'Saturate');wire(sharp,gate,'Input')
    masked=make(mat,'Multiply');wire(heat,masked,'A');wire(gate,masked,'B');wire(masked,consumer,'A')
    need(M.get_material_property_input_node(mat,unreal.MaterialProperty.MP_OPACITY)==opacity,'Opacity/clipping output preserved')
    need({n.get_name():str(n.get_editor_property('code')) for n in connected(mat) if n.get_class().get_name()=='MaterialExpressionCustom'}==customs,'Rune custom code preserved')
    M.layout_material_expressions(mat);M.recompile_material(mat);need(unreal.EditorAssetLibrary.save_loaded_asset(mat,only_if_is_dirty=False),'Save blade-only heat')
    need(all(sha(P/q)==h for q,h in protected.items()),'Unrelated game/source/raw-art modification')
    R.update(success=True,changed_asset=str(FILE.relative_to(P)),blade_columns_inclusive=[11,20],existing_vertical_start_unchanged=20/64,mask='saturate((5/32-abs(U-0.5))*512)',heat_intensity_and_timing_unchanged=True,runes_and_opacity_unchanged=True,protected_files=len(protected),backup=str(dest))
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'patch.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
