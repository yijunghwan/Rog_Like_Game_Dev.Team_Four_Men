// Render approved v22 functions only. Originals are never edited.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('C:/Users/ghksd/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const P=path.resolve(__dirname,'../..'),src=path.resolve(P,'../개발용_에셋/0.6.3/01_무기_리워크/02_검풍_피격_v22'),out=path.join(P,'Saved/WeaponRework063_20261115/PhaseFrames');
const rows=[
 {id:'Plant',clip:'AAA1S',life:.46,key:'Primary.14',anchor:'Origin'},
 {id:'Eruption',clip:'AAA1S',life:.5,key:'Second.14',anchor:'Origin',screen:true},
 {id:'TorchBurst',clip:'2S_nocharge',life:.7,key:'TorchNormal.21',anchor:'Player'},
 {id:'TorchFull',clip:'2S_full',life:.8,key:'TorchFull.21',anchor:'Player'},
 ...[0,1,2].map(i=>({id:'Knight'+i,clip:'3S_recast',life:.48,key:'Knight.'+i,anchor:'RoundCenter',index:i})),
 {id:'King',clip:'3S_recast',life:1.08,key:'King.0',anchor:'RoundCenter',screen:true},
 {id:'Crown',clip:'3S',life:3,key:'Initialize.31',anchor:'Player',follow:true,screen:true}
];
(async()=>{fs.mkdirSync(out,{recursive:true});const b=await chromium.launch({channel:'chrome',headless:true,args:['--allow-file-access-from-files']});try{
 const p=await b.newPage();await p.goto(pathToFileURL(path.join(src,'index.html')).href);await p.waitForFunction(()=>window.previewReady);
 for(const row of rows){await p.evaluate(id=>loadReviewClip(id),row.clip);
  const code=fs.readFileSync(path.join(src,'new-effects.js'),'utf8').replace('document.currentScript.src',JSON.stringify(pathToFileURL(path.join(src,'new-effects.js')).href)).replace(/\}\)\(\);\s*$/,'window.NativePhaseExport={planting,eruption,royalCrown,charge,magic};})();');
  await p.evaluate(async({code,row})=>{playing=false;const w=document.getElementById('new').contentWindow,c=w.document.createElement('canvas');c.width=c.height=640;const g=c.getContext('2d');const factory=row.clip.startsWith('2S')?w.makeTorchV06Effects:row.clip.startsWith('3S')?w.makeInheritanceEffects:null;w.phaseExport={c,g,fx:factory?.(g),row};w.eval(code);await w.NewWindReview.readyPromise;if(w.CutHitFX)for(const key of Object.keys(w.CutHitFX))if(typeof w.CutHitFX[key]==='function'&&/draw/.test(key))w.CutHitFX[key]=()=>({visible:false});}, {code,row});
  const folder=path.join(out,row.id);fs.mkdirSync(folder,{recursive:true});row.frames=Math.ceil(row.life*30);
  for(let i=0;i<row.frames;i++){
   const png=await p.evaluate(age=>{const w=document.getElementById('new').contentWindow,{c,g,fx,row}=w.phaseExport,N=w.NativePhaseExport;g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,640,640);g.imageSmoothingEnabled=false;
    if(row.id==='Plant'){w.weaponPreviewDriver.setTime(.383333+age);const s=w.weaponPreviewDriver.state();g.translate(160,160);N.planting(g,age-.116667,[160,160]);}
    else if(row.id==='Eruption'){w.weaponPreviewDriver.setTime(1.5+age);N.eruption(g,1.5+age,[320,320],false);N.eruption(g,1.5+age,[320,320],true);}
    else if(row.id==='TorchBurst')fx.sonicBoom([320,320],age);
    else if(row.id==='TorchFull'){w.weaponPreviewDriver.setTime(3+age);g.translate(80,66);fx.flameSweep([240,244],3+age,3,3.24,0);fx.cutPulse([240,244],age-.24,0);}
    else if(row.id.startsWith('Knight'))fx.stageStrike([320,320],age,row.index,['#A6C0CC','#BDAE80','#B58B88'][row.index],0);
    else if(row.id==='King')fx.strike([320,304],age,'all');
    else {const a=Math.min(1,age/.12)*Math.min(1,(3-age)/.18);N.royalCrown(g,[320,320],age,a*.8);N.charge(g,[320,320],age,82,a*.45);N.magic(g,[326,307],age,{count:4,radius:14,speed:12,label:'3S summon magic'});}
    return c.toDataURL();},i/30);fs.writeFileSync(path.join(folder,String(i).padStart(3,'0')+'.png'),Buffer.from(png.split(',')[1],'base64'));
  }console.log(row.id,row.frames);
 }
 fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify({source:'approved v22 phase draw functions',rows},null,2));
}finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1)});
