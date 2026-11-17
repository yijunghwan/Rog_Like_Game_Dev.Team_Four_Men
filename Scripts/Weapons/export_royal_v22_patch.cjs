// Compile the approved v22 royal draw functions. Never edit source art or motion.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('C:/Users/ghksd/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const P=path.resolve(__dirname,'../..'),src=path.resolve(P,'../개발용_에셋/0.6.3/01_무기_리워크/02_검풍_피격_v22'),out=path.join(P,'Saved/XPresentationPatch_20261116/Frames');
(async()=>{fs.mkdirSync(out,{recursive:true});const b=await chromium.launch({channel:'chrome',headless:true,args:['--allow-file-access-from-files']});try{
 const p=await b.newPage();await p.goto(pathToFileURL(path.join(src,'index.html')).href);await p.waitForFunction(()=>window.previewReady);await p.evaluate(()=>loadReviewClip('3S_recast'));
 const royal=fs.readFileSync(path.join(src,'royal-motion.js'),'utf8').replace(/\}\)\(\);\s*$/,'window.RoyalSourceExport={cfg,knightPose,kingPose,snapshots,scenario};})();');
 const effects=fs.readFileSync(path.join(src,'new-effects.js'),'utf8').replace('document.currentScript.src',JSON.stringify(pathToFileURL(path.join(src,'new-effects.js')).href)).replace(/\}\)\(\);\s*$/,'window.RoyalDecorExport={royalCrown,charge,magic};})();');
 await p.evaluate(({royal,effects})=>{playing=false;const w=document.getElementById('new').contentWindow;w.eval(royal);w.eval(effects);w.weaponPreviewDriver.setTime(3.1);const c=w.document.createElement('canvas');c.width=c.height=768;const g=c.getContext('2d');w.RoyalCompiler={c,g,fx:w.makeInheritanceEffects(g)};},{royal,effects});
 const manifest={fps:30,source:'approved v22 royal-motion/new-effects/OrganicWind/RouteParticles',stageStarts:await p.evaluate(()=>document.getElementById('new').contentWindow.RoyalSourceExport.cfg.stage_starts),knights:Array.from({length:12},()=>[]),king:[],crown:[]};
 for(let frame=0;frame<172;frame++){
  const rows=await p.evaluate(frame=>{const w=document.getElementById('new').contentWindow,E=w.RoyalSourceExport,{c,g,fx}=w.RoyalCompiler,rt=frame/30,t=E.scenario().recast+rt;w.weaponPreviewDriver.setTime(t);const s=w.weaponPreviewDriver.state(),snaps=E.snapshots(E.scenario()),origin=s.player;const result=[];
   function reset(anchor){g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,768,768);g.imageSmoothingEnabled=false;g.translate(384-anchor[0],384-anchor[1]);}
   function pack(){const data=g.getImageData(0,0,768,768).data;let x0=768,y0=768,x1=-1,y1=-1;for(let y=0;y<768;y++)for(let x=0;x<768;x++)if(data[(y*768+x)*4+3]){x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x);y1=Math.max(y1,y);}if(x1<0)return null;const crop=w.document.createElement('canvas');crop.width=x1-x0+1;crop.height=y1-y0+1;crop.getContext('2d').drawImage(c,x0,y0,crop.width,crop.height,0,0,crop.width,crop.height);return {width:crop.width,height:crop.height,pivot:[384-x0,384-y0],png:crop.toDataURL()};}
   for(let i=0;i<12;i++){
    const pose=s.knights[i]||E.knightPose(i,rt,snaps,origin),trail=s.trails.find(r=>r.id===pose.id);reset(pose.hand);
    if(trail)fx.knightWind(trail.points,trail.blade_points,trail.opacity,pose.style.width*pose.style.wind_width_scale,pose.style.accent,pose.stage,{id:pose.id,age:rt-(E.cfg.stage_starts[pose.stage]+pose.style.delay+pose.style.approach),span:pose.style.cut+pose.style.follow_seconds});
    const start=E.cfg.stage_starts[pose.stage]+pose.style.delay+pose.style.approach,end=start+pose.style.cut+pose.style.follow_seconds;
    w.RouteParticles.emit(g,{id:'knight-'+pose.id,time:rt,start,end,spacing:.07,life:.44,pal:w.OrganicWind.palette(pose.style.accent),sample:b=>{const z=E.knightPose(i,b,snaps,origin);return {position:z.hand.map((v,k)=>v+(z.tip[k]-v)*.78),angle:z.angle};}});
    result.push(pack());
   }
   const king=s.king;reset(king?.hand||origin);
   if(king){if(king.phase==='flight'||king.phase==='return'){
     const points=[];for(let n=18;n>=0;n--){const previous=E.kingPose(Math.max(E.cfg.main_departure,rt-n*.01),snaps,origin,s.player,t);if(previous)points.push(previous.normal_tip);}fx.ribbon(points,1,7,'#e7c57e','#896029');
    }else fx.corona(king.hand,t,king.giantAlpha,king.embedded_depth>0?king.ground_contact[1]:null);
    w.NewWindReview.kingPlunge(g,king,rt,E.cfg,at=>E.kingPose(at,snaps,origin,s.player,t));w.NewWindReview.kingPlunge(g,king,rt,E.cfg,at=>E.kingPose(at,snaps,origin,s.player,t),'front');
   }result.push(pack());
   if(frame<39){reset(origin);const N=w.RoyalDecorExport;N.royalCrown(g,origin,t,.7);N.charge(g,origin,t,120,.45);N.magic(g,[origin[0]+6,origin[1]-13],t,{count:4,radius:14,speed:12,label:'3S summon magic'});result.push(pack());}
   return result;
  },frame);
  for(let i=0;i<rows.length;i++){const group=i<12?'Knight'+i:i===12?'King':'RecastCrown',row=rows[i];if(row){const folder=path.join(out,group);fs.mkdirSync(folder,{recursive:true});row.file=path.join(folder,String(frame).padStart(3,'0')+'.png');fs.writeFileSync(row.file,Buffer.from(row.png.split(',')[1],'base64'));delete row.png;}if(i<12)manifest.knights[i].push(row);else if(i===12)manifest.king.push(row);else manifest.crown.push(row);}
 }
 fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2));console.log(JSON.stringify({knights:manifest.knights.map(r=>r.filter(Boolean).length),king:manifest.king.filter(Boolean).length,crown:manifest.crown.length}));
}finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1)});
