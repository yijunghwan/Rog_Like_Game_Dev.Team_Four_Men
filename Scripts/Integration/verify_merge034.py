"""Verify both parents' exclusive changes and every materialized LFS object."""
import pathlib,subprocess,json,re,hashlib
P=pathlib.Path(__file__).resolve().parents[2];O=P/'Saved/Integration034';O.mkdir(parents=True,exist_ok=True)
def git(*args):return subprocess.check_output(['git',*args],cwd=P)
def tree(ref):
    result={}
    for row in git('ls-tree','-r','-z',ref).split(b'\0'):
        if row:
            meta,name=row.split(b'\t',1);result[name.decode()]=meta.split()[2].decode()
    return result
ours=tree('1e9472e');theirs=tree('fad8473');base=tree(git('merge-base','1e9472e','fad8473').decode().strip());index={}
for row in git('ls-files','--stage','-z').split(b'\0'):
    if row:
        meta,name=row.split(b'\t',1);mode,oid,stage=meta.split();assert stage==b'0','Unresolved conflict';index[name.decode()]=oid.decode()
a={n for n in set(ours)|set(base) if ours.get(n)!=base.get(n)};b={n for n in set(theirs)|set(base) if theirs.get(n)!=base.get(n)}
managed={'LOCAL_PATCHES.md','Scripts/Player/test_local_0333.py'}
for names,parent,label in [(a-b,ours,'ours'),(b-a,theirs,'update')]:
    wrong=[n for n in names if n not in managed and index.get(n)!=parent.get(n)];assert not wrong,(label,wrong)
oids=sorted(set(index.values()));raw=subprocess.run(['git','cat-file','--batch'],cwd=P,input=('\n'.join(oids)+'\n').encode(),capture_output=True,check=True).stdout
blobs={};offset=0
for oid in oids:
    end=raw.index(b'\n',offset);header=raw[offset:end].split();size=int(header[2]);offset=end+1;data=raw[offset:offset+size];offset+=size+1
    if data.startswith(b'version https://git-lfs.github.com/spec/v1\n'):blobs[oid]=data.decode()
count=total=0
for name,oid in index.items():
    if oid not in blobs:continue
    pointer=blobs[oid];expected=re.search(r'oid sha256:(\w+)',pointer).group(1);size=int(re.search(r'size (\d+)',pointer).group(1));f=P/name
    assert f.is_file() and f.stat().st_size==size,('Missing/truncated LFS',name)
    assert hashlib.sha256(f.read_bytes()).hexdigest()==expected,('LFS SHA mismatch',name)
    count+=1;total+=size
assert not git('ls-files','ArtSource').strip()
assert (P/'VERSION').read_text().strip()=='0.3.4'
report={'success':True,'sourceCommit':'1e9472e','updateCommit':'fad8473','oursExclusiveChanges':len(a-b),'updateExclusiveChanges':len(b-a),'overlappingPaths':sorted(a&b),'lfsFiles':count,'lfsBytes':total,'trackedArtSource':0,'version':'0.3.4'}
(O/'integrity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
