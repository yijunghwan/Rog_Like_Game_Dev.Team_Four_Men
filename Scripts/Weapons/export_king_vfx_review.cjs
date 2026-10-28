// Deterministic pixel asset compilation; approved blade/knight art is untouched.
const fs=require('fs'),path=require('path'),vm=require('vm');
const sharp=require('C:/Users/ghksd/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp');
const base=path.resolve(__dirname,'../../..'),gallery=path.join(base,'Weapon_Design_Gallery');
const output=path.join(base,'Action_RogueLike/Saved/ExcaliburVfxReview_20261014/Frames');fs.mkdirSync(output,{recursive:true});
const source=JSON.parse(fs.readFileSync(path.join(gallery,'Inheritance/Sources/inheritance_v06_motion_samples.json'),'utf8')).motions.full;
const ctx={window:{}};vm.createContext(ctx);vm.runInContext(fs.readFileSync(path.join(gallery,'Inheritance/inheritance_v05_vfx.js'),'utf8'),ctx);
function canvas(){const data=Buffer.alloc(512*512*4),stack=[];let ox=0,oy=0;return{data,fillStyle:'#ffffff',globalAlpha:1,
 save(){stack.push([this.fillStyle,this.globalAlpha,ox,oy]);},restore(){[this.fillStyle,this.globalAlpha,ox,oy]=stack.pop();},translate(x,y){ox+=x;oy+=y;},
 fillRect(x,y,w,h){const rgb=[0,2,4].map(i=>parseInt(this.fillStyle.slice(1+i,3+i),16)),a=Math.max(0,Math.min(1,this.globalAlpha));if(!a)return;
 for(let yy=Math.max(0,Math.floor(y+oy));yy<Math.min(512,Math.ceil(y+oy+h));yy++)for(let xx=Math.max(0,Math.floor(x+ox));xx<Math.min(512,Math.ceil(x+ox+w));xx++){
 const p=(yy*512+xx)*4,old=data[p+3]/255,na=a+old*(1-a);for(let k=0;k<3;k++)data[p+k]=Math.round((rgb[k]*a+data[p+k]*old*(1-a))/na);data[p+3]=Math.round(255*na);}}};}
const rowAt=t=>source.reduce((a,b)=>Math.abs(b.rt-t)<Math.abs(a.rt-t)?b:a);
async function write(f,c){let x0=512,y0=512,x1=-1,y1=-1;for(let y=0;y<512;y++)for(let x=0;x<512;x++)if(c.data[(y*512+x)*4+3]){x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x);y1=Math.max(y1,y);}
 if(x1<0)return null;const width=x1-x0+1,height=y1-y0+1,file=path.join(output,'king_v2_'+String(f).padStart(3,'0')+'.png');
 await sharp(c.data,{raw:{width:512,height:512,channels:4}}).extract({left:x0,top:y0,width,height}).png().toFile(file);return{file,width,height,pivot:[256-x0,256-y0]};}
(async()=>{const manifest={fps:30,king:[],source:'approved v06; return-only history; sampled world anchor; impact wake cutoff'};
 for(let f=0;f<172;f++){const t=f/30,r=rowAt(t),k=r.king,c=canvas();if(k){c.translate(256-k.hand[0],256-k.hand[1]);const fx=ctx.window.makeInheritanceEffects(c);
 if(k.phase==='return'||k.phase==='flight'){
  // No history crosses giant->normal transition; prune duplicate positions.
  const pts=source.filter(v=>v.rt>=t-.18&&v.rt<=r.rt&&v.king?.phase===k.phase).map(v=>v.king.normal_tip).filter((p,i,a)=>!i||Math.hypot(p[0]-a[i-1][0],p[1]-a[i-1][1])>.2);
  const fade=k.phase==='return'?Math.min(1,Math.max(0,(5.7-t)/.08)):1;
  if(pts.length>1)fx.ribbon(pts,fade,5,'#e7c57e','#896029');
 }
 if(k.giantAlpha>0){fx.corona(k.hand,r.time,k.giantAlpha,k.embedded_depth>0?k.ground_contact[1]:null);
  // Falling wake ends at impact, never remains above the embedded pommel.
  if(t>=4.25&&t<4.42)fx.kingWake([k.hand[0]+.5,k.hand[1]-23],Math.max(0,Math.min(1,(t-4.25)/.17)));
 }}manifest.king.push(await write(f,c));}
 fs.writeFileSync(path.join(output,'manifest.json'),JSON.stringify(manifest,null,2));console.log(JSON.stringify({frames:manifest.king.filter(Boolean).length,output}));
})().catch(e=>{console.error(e);process.exit(1);});
