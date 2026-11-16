// Export the approved source's own draw functions, with no background, body, weapon or fake hits.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('C:/Users/ghksd/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const P=path.resolve(__dirname,'../..'),root=path.resolve(P,'../개발용_에셋/0.6.3/01_무기_리워크/02_검풍_피격_v22'),out=path.join(P,'Saved/WeaponRework063_20261115/WindFrames');
const wanted=['A','AA','AAA','1S','A1S','AA1S'];
(async()=>{fs.mkdirSync(out,{recursive:true});const browser=await chromium.launch({channel:'chrome',headless:true,args:['--allow-file-access-from-files']});try{
 const page=await browser.newPage();await page.goto(pathToFileURL(path.join(root,'index.html')).href);await page.waitForFunction(()=>document.getElementById('new').contentWindow.NewWindReview?.ready);
 const rows=[];
 for(const id of wanted){
  await page.evaluate(id=>[...document.querySelectorAll('#tabs button')].find(b=>b.textContent===id).click(),id);
  await page.waitForFunction(id=>document.getElementById('status').textContent===id+' · 재생 준비 완료',id);
  const meta=await page.evaluate(()=>{
   playing=false;const w=document.getElementById('new').contentWindow,c=w.document.createElement('canvas');c.width=c.height=320;const g=c.getContext('2d');w.exportWind={canvas:c,g,depth:0,calls:{},events:[]};const X=w.exportWind;
   function copy(ctx){g.setTransform(ctx.getTransform());g.globalAlpha=ctx.globalAlpha;g.globalCompositeOperation=ctx.globalCompositeOperation;g.imageSmoothingEnabled=false;}
   function wrap(obj,key,index=0){const old=obj?.[key];if(typeof old!=='function')return;obj[key]=function(...args){const ctx=args[index];if(X.depth||!ctx?.getTransform)return old.apply(this,args);if(key==='draw'&&Array.isArray(args[2]))for(const e of args[2])X.events.push({start:e.start,end:e.end,id:e.id});X.calls[key]=(X.calls[key]||0)+1;copy(ctx);const dup=args.slice();dup[index]=g;X.depth++;try{old.apply(this,dup);return old.apply(this,args)}finally{X.depth--}};}
   wrap(w.NewWindReview,'swing');wrap(w.ApprovedThrust32,'draw');
   for(const key of Object.keys(w.OrganicWind||{}))wrap(w.OrganicWind,key);
   wrap(w.RouteParticles,'emit');
   if(w.CutHitFX){for(const k of Object.keys(w.CutHitFX))if(typeof w.CutHitFX[k]==='function'&&/draw/i.test(k))w.CutHitFX[k]=()=>({visible:false});}
   w.NewWindReview.hitsEnabled=false;const h=w.document.getElementById('specialVfx');if(h)h.checked=false;
   const capture=w.NewWindReview.swing;w.NewWindReview.swing=function(ctx,e){X.events.push({start:e.start,end:e.end,id:e.id});return capture(ctx,e)};
   return {clip:{...selected},anchor:[160,160],pixelUnit:1};
  });
  const folder=path.join(out,id);fs.mkdirSync(folder,{recursive:true});let nonempty=0;
  for(let i=0;i<Math.ceil(meta.clip.duration*30);i++){
   const r=await page.evaluate(t=>{const w=document.getElementById('new').contentWindow,X=w.exportWind;X.g.setTransform(1,0,0,1,0,0);X.g.clearRect(0,0,320,320);w.weaponPreviewDriver.setTime(selected.start+t);const a=X.g.getImageData(0,0,320,320).data;let count=0;for(let k=3;k<a.length;k+=4)if(a[k])count++;return{png:X.canvas.toDataURL(),pixels:count};},i/30);
   fs.writeFileSync(path.join(folder,String(i).padStart(3,'0')+'.png'),Buffer.from(r.png.split(',')[1],'base64'));if(r.pixels)nonempty++;
  }
  meta.calls=await page.evaluate(()=>document.getElementById('new').contentWindow.exportWind.calls);meta.events=await page.evaluate(()=>document.getElementById('new').contentWindow.exportWind.events);
  const starts=meta.events.map(e=>e.start).filter(Number.isFinite);meta.primaryStart=['AAA','1S'].includes(id)?.7:Math.min(...starts);
  meta.anchor=await page.evaluate(t=>{const w=document.getElementById('new').contentWindow;w.weaponPreviewDriver.setTime(t);return w.weaponPreviewDriver.state().player;},meta.primaryStart);
  meta.frames=Math.ceil(meta.clip.duration*30);meta.nonempty=nonempty;rows.push(meta);console.log(id,nonempty,meta.calls);
 }
 fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify({source:'approved v22 draw functions',fps:30,canvas:[320,320],rows},null,2));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
