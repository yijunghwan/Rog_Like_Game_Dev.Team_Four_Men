const fs=require('fs'),path=require('path'),crypto=require('crypto');
const root=path.resolve(__dirname,'../..'),out=path.join(root,'Saved/DotOptions_20261023');fs.mkdirSync(out,{recursive:true});
const changed=['Public/Foundation/Combat/ARDotTypes.h','Public/Foundation/Combat/ARCombatSubsystem.h','Private/Foundation/Combat/ARCombatSubsystem.cpp','Public/Foundation/Blueprint/ARCombatBlueprintLibrary.h','Private/Foundation/Blueprint/ARCombatBlueprintLibrary.cpp','Private/Foundation/Tests/ARFoundationComponentTests.cpp'].map(f=>'Source/Action_RogueLike/'+f);
const walk=d=>fs.readdirSync(d,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(d,e.name)):[path.join(d,e.name)]),sha=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const baseline=path.join(out,'before.json');
if(process.argv[2]==='before'){
 if(fs.existsSync(baseline))throw Error('Do not overwrite baseline');
 const hashes=Object.fromEntries(['Content','Source','Config'].flatMap(d=>walk(path.join(root,d))).concat(path.join(root,'VERSION')).map(f=>[path.relative(root,f).replaceAll('\\','/'),sha(f)]));
 for(const f of changed){const dest=path.join(out,'Before',f);fs.mkdirSync(path.dirname(dest),{recursive:true});fs.copyFileSync(path.join(root,f),dest);}
 fs.writeFileSync(baseline,JSON.stringify({changed,hashes}));console.log('BASELINE COMPLETE '+Object.keys(hashes).length);
}else{
 const b=JSON.parse(fs.readFileSync(baseline));const actual=Object.keys(b.hashes).filter(f=>!fs.existsSync(path.join(root,f))||sha(path.join(root,f))!==b.hashes[f]),unexpected=actual.filter(f=>!b.changed.includes(f));
 const added=['Content','Source','Config'].flatMap(d=>walk(path.join(root,d))).map(f=>path.relative(root,f).replaceAll('\\','/')).filter(f=>!(f in b.hashes));
 const report={success:unexpected.length===0&&added.length===0,protected:Object.keys(b.hashes).length-b.changed.length,changed:actual,unexpected,added};fs.writeFileSync(path.join(out,'protection.json'),JSON.stringify(report,null,2));console.log(report);if(!report.success)process.exitCode=1;
}
