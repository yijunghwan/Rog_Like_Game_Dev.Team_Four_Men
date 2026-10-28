"""Editor-only graph construction helpers; generated BP executes native nodes."""
from pathlib import Path
import unreal
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;A=unreal.EditorAssetLibrary
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/PlayerPixel_20261018';OUT.mkdir(parents=True,exist_ok=True)
LIB='/Script/Action_RogueLike.';ENG='/Script/Engine.'
def need(ok,label):
    if not ok:raise RuntimeError(label)
def save(asset):need(A.save_loaded_asset(asset,only_if_is_dirty=False),'Save '+asset.get_path_name())
def compile_bp(bp):
    ok=B.compile_blueprint(bp);errors=[]
    for graph in B.list_graphs(bp):
        errors.extend(str(n.get_editor_property('ErrorMsg'))for n in G.get_graph_editor(graph).list_nodes_with_errors())
    need(ok and not errors,'Compile '+bp.get_name()+': '+str(errors))
def kind(name):
    if not isinstance(name,str):return name
    if name.startswith('array:'):return B.get_array_type(kind(name[6:]))
    if name in ['vector','rotator']:return B.get_struct_type(unreal.load_object(None,'/Script/CoreUObject.'+name.title()))
    if name.startswith('AR'):return B.get_struct_type(unreal.load_object(None,LIB+name))
    if name=='flipbook':return B.get_object_reference_type(unreal.PaperFlipbook)
    return B.get_basic_type_by_name(name)
def declare(bp,name,inputs=None,outputs=None):
    graph=G.create_and_edit_function_graph(bp,name)
    need(graph,'Create graph '+name)
    for key,typ in (inputs or {}).items():graph.add_graph_input_parameter(key,kind(typ))
    for key,typ in (outputs or {}).items():graph.add_graph_output_parameter(key,kind(typ))
    graph.set_function_is_public();return graph
def variable(bp,name,typ,default=''):
    ed=G.get_graph_editor(B.find_event_graph(bp));need(ed.add_member_variable(name,kind(typ),default),'Variable '+name)
    B.set_blueprint_variable_category(bp,name,'Player Pixel|Presentation')
def pin(node,name,output=False):
    p=node.find_output_pin(name)if output else node.find_input_pin(name)
    if not p.is_valid():
        matches=[p for p in node.list_all_pins()if str(p.get_pin_name()).replace(' ','')==name.replace(' ','')]
        if len(matches)==1:p=matches[0]
    need(p.is_valid(),'Pin '+node.get_name()+'.'+name+' '+str([str(p.get_pin_name())for p in node.list_all_pins()]));return p
class V:
    def __init__(self,node,name='ReturnValue'):self.node,self.name=node,name
    def handle(self):return pin(self.node,self.name,True)
def put(node,name,value):
    p=pin(node,name)
    if isinstance(value,V):need(value.handle().try_create_connection(p),'Connect '+value.name+' -> '+name)
    else:
        if isinstance(value,bool):value=str(value).lower()
        elif isinstance(value,unreal.Object):value=value.get_path_name()
        need(p.set_pin_value(str(value)),'Literal '+name+'='+str(value))
class Graph:
    def __init__(self,bp,name,event=False):
        self.bp,self.name=bp,name;self.used_result=False
        if event:
            self.ed=G.get_graph_editor(B.find_event_graph(bp))
            ghost=[n for n in self.ed.list_all_nodes()if n.get_class().get_name()=='K2Node_Event'and pin(n,'then',True).is_valid()and not pin(n,'then',True).list_connected_pins()]
            if ghost:self.ed.remove_nodes(ghost)
            self.entry=self.ed.find_event_node(name)or B.add_event_override(bp,name,unreal.IntPoint(0,0));need(self.entry,'Event '+name)
        else:
            self.ed=G.get_graph_editor_by_name(bp,name);need(self.ed,'Find graph '+name)
            nodes=self.ed.list_all_nodes();results=[n for n in nodes if n.get_class().get_name()=='K2Node_FunctionResult'];keep=[n for n in nodes if n.get_class().get_name()=='K2Node_FunctionEntry']+results[:1]
            self.ed.remove_nodes([n for n in nodes if n not in keep]);self.entry=keep[0]
            for n in results[:1]:
                for p in n.list_all_pins():p.break_pin_links()
        pin(self.entry,'then',True).break_pin_links();self.cursor=V(self.entry,'then')
    def input(self,name):return V(self.entry,name)
    def at(self,cursor):self.cursor=cursor;return self
    def node(self,n,/,**kwargs):
        need(n,'Node '+self.name)
        for k,v in sorted(kwargs.items(),key=lambda p:0 if isinstance(p[1],V)else 1):put(n,k,v)
        e=next((p for p in n.list_all_pins()if str(p.get_pin_name())=='execute'),None)
        if e and e.is_valid()and self.cursor:need(self.cursor.handle().try_create_connection(e),'Exec '+self.name);self.cursor=V(n,'then')
        return n
    def call(self,path,/,**kwargs):
        (OUT/'last_operation.txt').write_text(self.name+' '+path,encoding='utf-8')
        outer,_,fn=path.rpartition('.');need(unreal.load_object(None,outer+':'+fn),'Missing function '+path)
        n=self.ed.add_call_function_node(path)
        if n.get_class().get_name()=='K2Node_PromotableOperator':
            lit='MakeLiteralInt64'if'Int64'in fn else'MakeLiteralInt'if'IntInt'in fn or fn in ['Min','Max']else'MakeLiteralDouble'
            converted={}
            for key,v in kwargs.items():
                if isinstance(v,bool):v=V(self.engine('KismetSystemLibrary.MakeLiteralBool',Value=v))
                elif isinstance(v,(int,float)):v=V(self.engine('KismetSystemLibrary.'+lit,Value=v))
                elif isinstance(v,str)and'NameName'in fn:v=V(self.engine('KismetSystemLibrary.MakeLiteralName',Value=v))
                converted[key]=v
            kwargs=converted
        return self.node(n,**kwargs)
    def engine(self,path,/,**kwargs):return self.call('/Script/'+('Paper2D'if path.startswith('Paper')else'Engine')+'.'+path,**kwargs)
    def api(self,path,/,**kwargs):return self.call(LIB+path,**kwargs)
    def own(self,path,/,**kwargs):return self.call(B.generated_class(self.bp).get_path_name()+'.'+path,**kwargs)
    def pure(self,path,/,**kwargs):return V(self.call(path,**kwargs))
    def math(self,func,/,**kwargs):return V(self.engine('KismetMathLibrary.'+func,**kwargs))
    def action(self,name,/,**kwargs):return self.node(self.ed.create_node_from_name(name,unreal.Vector2D(0,0),[]),**kwargs)
    def split(self,name,value):
        n=self.action('Utilities|Struct|Break'+name,**{name:value});return lambda k:V(n,k)
    def get(self,name):return V(self.node(self.ed.add_get_member_variable_node(name)),name)
    def set(self,name,value):return self.node(self.ed.add_set_member_variable_node(name),**{name:value})
    def branch(self,condition):
        n=self.node(self.ed.add_branch_node(),Condition=condition);self.cursor=V(n,'then');return V(n,'else')
    def result(self,**values):
        existing=[n for n in self.ed.list_all_nodes()if n.get_class().get_name()=='K2Node_FunctionResult'];n=existing[0]if existing and not self.used_result else self.ed.add_return_node();self.used_result=True;return self.node(n,**values)
    def add(self,a,b):return self.math('Add_DoubleDouble',A=a,B=b)
    def sub(self,a,b):return self.math('Subtract_DoubleDouble',A=a,B=b)
    def mul(self,a,b):return self.math('Multiply_DoubleDouble',A=a,B=b)
    def div(self,a,b):return self.math('Divide_DoubleDouble',A=a,B=b)
    def gt(self,a,b):return self.math('Greater_DoubleDouble',A=a,B=b)
    def ge(self,a,b):return self.math('GreaterEqual_DoubleDouble',A=a,B=b)
    def lt(self,a,b):return self.math('Less_DoubleDouble',A=a,B=b)
    def yes(self,a,b):return self.math('BooleanAND',A=a,B=b)
    def either(self,a,b):return self.math('BooleanOR',A=a,B=b)
    def no(self,a):return self.math('Not_PreBool',A=a)
    def nameeq(self,a,b):return self.math('EqualEqual_NameName',A=a,B=b)
    def now(self,group='Player'):return V(self.api('ARTimeBlueprintLibrary.GetTimeGroupSeconds',TimeGroup=group))
    def actions(self):return V(self.api('ARBaseCharacter.GetActionComponent'))
    def active(self,handle):return V(self.api('ARActionComponent.IsActionActive',self=self.actions(),Handle=handle))
    def samehandle(self,a,b):
        aa,bb=self.split('ARActionHandle',a),self.split('ARActionHandle',b)
        guid=V(self.engine('KismetGuidLibrary.EqualEqual_GuidGuid',A=aa('Id'),B=bb('Id')))
        serial=self.math('EqualEqual_Int64Int64',A=aa('Serial'),B=bb('Serial'))
        owner=self.math('EqualEqual_ObjectObject',A=aa('Owner'),B=bb('Owner'))
        return self.yes(guid,self.yes(serial,owner))
    def arrayget(self,array,index):return V(self.engine('KismetArrayLibrary.Array_Get',TargetArray=array,Index=index),'Item')
    def valid(self,obj):return V(self.engine('KismetSystemLibrary.IsValid',Object=obj))
    def sprite(self):return self.get('Sprite')
    def camera(self):return V(self.api('ARPlayerCharacter.GetTopDownCamera'))
    def aim(self):return V(self.api('ARBaseCharacter.GetAimDirection'))
    def direction(self,vector):return V(self.own('BodyDirectionIndex',Direction=vector),'Index')
    def draw(self,motion,di,frame):return self.own('DrawBodyFrame',Motion=motion,DirectionIndex=di,Frame=frame)
    def present(self,motion,di,elapsed,duration,loop=False):return self.own('PresentBodyMotion',Motion=motion,DirectionIndex=di,Elapsed=elapsed,Duration=duration,Loop=loop)
def tidy(bp):
    for graph in B.list_graphs(bp):
        ed=G.get_graph_editor(graph)
        for i,n in enumerate(ed.list_all_nodes()):n.set_node_pos(unreal.IntPoint((i//4)*400,(i%4)*240))
        for n in ed.list_comment_nodes():ed.remove_comment_node(n)
