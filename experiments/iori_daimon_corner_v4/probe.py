"""Local comparison against P1's recorded pads, separate from adaptive games."""
from pathlib import Path
import sys, tempfile
OUT=Path(__file__).resolve().parent
V3=OUT.parent/'iori_daimon_corner_v3'
sys.path.insert(0,str(V3))
from cases import BASE,lab,ref,fb,life,READY,dump
from escapes import defense

def probe():
    tape=ref.rows(V3/'adaptive2/r04/frames.csv')
    results=[]
    with lab() as c,tempfile.TemporaryDirectory() as td:
        c.load(BASE/'show10/183.state')
        p=Path(td)/'prior.state'
        for f,r in enumerate(tape,1):
            if f>1420:break
            if f in (1279,1284,1289,1314,1316):
                c.save(p)
                d,i=fb.fighters(c.ram())
                print(f,d.animation,i.animation,hex(i.routine),i.routine in READY,abs(d.x-i.x))
                for name,pad in [('original',None),('guard',0),('2B',288),('2A',33),('5A',1),('2D',544),('5C',2)]:
                    c.load(p)
                    d,i=fb.fighters(c.ram())
                    h,p1=life(i),life(d)
                    hits=[]
                    for t,z in enumerate(tape[f-1:f+99]):
                        button=int(z['iori_pad']) if pad is None else pad if pad and t<4 else defense(d,i)
                        before=life(d),life(i)
                        c.step(int(z['daimon_pad']),button)
                        d,i=fb.fighters(c.ram())
                        if (life(d),life(i))!=before:hits.append([t+f,d.animation,i.animation])
                    results.append(dict(frame=f,mode=name,damage=p1-life(d),taken=h-life(i),hits=str(hits)))
                c.load(p)
            c.step(int(r['daimon_pad']),int(r['iori_pad']))
            d,i=fb.fighters(c.ram())
            assert (d.animation,i.animation,d.x,i.x,life(i),life(d))==tuple(int(r[x]) for x in 'daimon_act iori_act daimon_x iori_x iori_hp daimon_hp'.split()),f
        dump(OUT/'probe.csv',results)
if __name__=='__main__':probe()
