// Compile the shared canvas VFX coordinates without changing approved sword art.
const fs=require('fs'),path=require('path'),vm=require('vm');
const sharp=require('C:/Users/ghksd/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp');
const base=path.resolve(__dirname,'../../..'),out=path.join(base,'Action_RogueLike/Saved/ExcaliburThrustWind_20261014/Frames');
fs.mkdirSync(out,{recursive:true});const scope={window:{}};vm.createContext(scope);
vm.runInContext(fs.readFileSync(path.join(base,'Weapon_Design_Gallery/Excalibur_VFX_Review/dist/assets/thrust_wind.js'),'utf8'),scope);
function canvas(){const data=Buffer.alloc(128*80*4);return{data,fillStyle:'#ffffff',globalAlpha:1,fillRect(x,y,w,h){
 const rgb=[0,2,4].map(i=>parseInt(this.fillStyle.slice(1+i,3+i),16)),a=Math.max(0,Math.min(1,this.globalAlpha));
 for(let yy=Math.max(0,Math.floor(y+40));yy<Math.min(80,Math.ceil(y+40+h));yy++)for(let xx=Math.max(0,Math.floor(x+16));xx<Math.min(128,Math.ceil(x+16+w));xx++){
  const p=(yy*128+xx)*4,old=data[p+3]/255,na=a+old*(1-a);if(!na)continue;for(let k=0;k<3;k++)data[p+k]=Math.round((rgb[k]*a+data[p+k]*old*(1-a))/na);data[p+3]=Math.round(255*na);
 }}};}
(async()=>{const manifest={fps:8,pivot:[16,40],width:128,height:80,body_length:72,body_width:24,basic:[],knight:[]};
 for(const kind of ['basic','knight'])for(let f=0;f<(kind==='basic'?3:4);f++){
  const c=canvas();scope.window.drawExcaliburThrustWind(c,kind==='basic',.055+f/8);const file=path.join(out,kind+'_thrust_wind_v2_'+f+'.png');
  await sharp(c.data,{raw:{width:128,height:80,channels:4}}).png().toFile(file);manifest[kind].push({file,frame:f});
 }
 fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2));console.log(JSON.stringify({frames:7,output:out}));
})().catch(e=>{console.error(e);process.exit(1);});
