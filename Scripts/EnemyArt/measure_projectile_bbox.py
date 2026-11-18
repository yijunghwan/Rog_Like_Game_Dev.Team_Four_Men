import zlib, struct, glob, math, sys, json
def alpha_bbox(fn):
    d=open(fn,'rb').read(); i=8; idat=b''; plte=None; trns=None
    while i<len(d):
        n,t=struct.unpack('>I4s',d[i:i+8]); c=d[i+8:i+8+n]; i+=12+n
        if t==b'IHDR': w,h,bd,ct,_,_,il=struct.unpack('>IIBBBBB',c)
        elif t==b'IDAT': idat+=c
        elif t==b'tRNS': trns=c
    assert bd==8 and il==0, (fn,bd,il)
    bpp={6:4,2:3,3:1,4:2,0:1}[ct]; raw=zlib.decompress(idat); stride=w*bpp
    rows=[]; prev=bytearray(stride); p=0
    for y in range(h):
        f=raw[p]; line=bytearray(raw[p+1:p+1+stride]); p+=1+stride
        for x in range(stride):
            a=line[x-bpp] if x>=bpp else 0; b=prev[x]; cc=prev[x-bpp] if x>=bpp else 0
            if f==1: line[x]=(line[x]+a)&255
            elif f==2: line[x]=(line[x]+b)&255
            elif f==3: line[x]=(line[x]+(a+b)//2)&255
            elif f==4:
                pa,pb,pc=abs(b-cc),abs(a-cc),abs(a+b-2*cc)
                line[x]=(line[x]+(a if pa<=pb and pa<=pc else b if pb<=pc else cc))&255
        rows.append(line); prev=line
    def A(x,y):
        r=rows[y]
        if ct==6: return r[x*4+3]
        if ct==4: return r[x*2+1]
        if ct==3: return trns[r[x]] if trns and r[x]<len(trns) else 255
        return 255
    pts=[(x,y) for y in range(h) for x in range(w) if A(x,y)>0]
    PTS.extend(pts)
    xs=[p[0] for p in pts];ys=[p[1] for p in pts]
    return (w,h),(min(xs),min(ys),max(xs)+1,max(ys)+1)
PTS=[]
sets = {
 'GoblinArrow': ['Ch1/GoblinArcher/Projectiles/GoblinArrow/GoblinArrow_Flight_E.png'],
 'OrcArrow': ['Ch2/OrcArcher/Projectiles/OrcArrow/OrcArrow_Flight_E.png'],
 'GolemBolt': ['Ch3/GolemArcher/Projectiles/GolemBolt/GolemBolt_Flight_E.png'],
 'ShamanFireball': sorted(glob.glob('Ch2/OrcShaman/Effects/Fire/Projectile/OrcShaman_Fireball_R_0*.png')),
 'ShamanWaterOrb': sorted(glob.glob('Ch2/OrcShaman/Effects/Water/Projectile/OrcShaman_WaterOrb_0*.png')),
 'LordFireball': sorted(glob.glob('Ch2/OrcLord/Effects/Fire/Projectile/OrcLord_LordFireball_R_0*.png')),
 'LordWaterOrb': sorted(glob.glob('Ch2/OrcLord/Effects/Water/Projectile/OrcLord_LordWaterOrb_0*.png')),
 'LordEarth': sorted(glob.glob('Ch2/OrcLord/Effects/Earth/Projectile/OrcLord_LordEarth_R_0*.png')),
}
res={}
for k,fs in sets.items():
    PTS.clear();x0=y0=10**9;x1=y1=-1
    for f in fs:
        size,b=alpha_bbox(f); x0=min(x0,b[0]);y0=min(y0,b[1]);x1=max(x1,b[2]);y1=max(y1,b[3])
    w,h=x1-x0,y1-y0
    res[k]=dict(frames=len(fs),canvas=size,bbox=[x0,y0,x1,y1],center=[(x0+x1)/2,(y0+y1)/2],half_diag_px=round(math.hypot(w,h)/2,2))
    cx,cy=res[k]['center']; res[k]['enclose_px']=round(max(math.hypot(max(abs(x-cx),abs(x+1-cx)),max(abs(y-cy),abs(y+1-cy))) for x,y in set(PTS)),2)
    print(k,res[k])
json.dump(res,open(sys.argv[1],'w'),indent=1)
