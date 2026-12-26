"""Scripted tests only. Never alter CPUs or meters in the benchmark."""
import csv,json
from pathlib import Path
from probe import fighters
from aes_hp import read_life
from roll import orient
from link17 import Link,ROWS,COLS,form
B=Path(__file__).resolve().parent
FIELDS='ch ex side lag desired gap stock row reply dt at jd_f jab_f jab_gap head_key head_f throw_f act dmg cost spent complete utility'.split()
def inputs(reply,n):
    return {'idle':0,'crouch':96,'retreat':64,'walk':128 if n<21 else 0,
            'hop':144 if 7<=n<9 else 512 if 18<=n<20 else 0,
            'jab':1 if n>=14 and n%6==2 else 0,'roll':131 if 12<=n<15 else 0}[reply]

def measure(c,r,net,neutral,setup,roster,tmp,task,shard,np):
    replay=task=='recheck'
    if replay:task='table'
    sweep=task in ('sweep','spacing')
    assert sweep or task in ('table','check')
    if task=='spacing':roster=[item for item in roster if item[0] in (3,37)]
    cfg={} if sweep else json.loads((B/'profiles.json').read_text())
    path=B/'results'/f'{task}-{shard:02d}.csv'
    if replay:path=B/'logs'/f'recheck-{shard:02d}.csv'
    with path.open('w',newline='') as file:
        w=csv.writer(file);w.writerow(FIELDS)
        for ch,ex in roster[shard::np]:
            profile=cfg.get(form(ch,ex))
            for side in ([0] if sweep else [0,1]):
                lag={'sweep':110,'spacing':110,'table':117,'check':129}[task]
                # Some preloaded CPU commands can survive handoff. Reject damaged
                # or non-neutral rehearsals before sampling any cell.
                for trial in range(lag,lag+12):
                    setup(c,r,side,trial,ch,ex)
                    r[0x8471-side*512]=1-side
                    for _ in range(45):c.step(0,0)
                    left,right=fighters(r)
                    if task in ('spacing','sweep') or (left.hp==right.hp==103 and max(left.animation,right.animation)<80):
                        lag=trial
                        break
                else:raise RuntimeError(('initial posture',ch,side))
                anchor=tmp/'anchor.state';st=tmp/'start.state';c.save(anchor)
                sign=1-2*side
                def pair():return fighters(r)[::sign]
                def drive(a,b):c.step(b,a) if side else c.step(a,b)
                addr=0x82e2+512*side
                for desired in ([62,72,80,88,96,104,114] if sweep else [profile['target']]):
                    c.load(anchor)
                    # Terry and Shingo can already be close after the walk-in.
                    if task!='sweep' and abs(pair()[0].x-pair()[1].x)<desired:
                        for _ in range(120):
                            d,p=pair()
                            if abs(d.x-p.x)>=desired+6:break
                            drive(orient(64,sign),0)
                        for _ in range(12):c.step(0,0)
                    for _ in range(130):
                        d,p=pair()
                        if abs(d.x-p.x)<=desired:break
                        drive(orient(128,sign),0)
                    for _ in range(16):c.step(0,0)
                    d,p=pair();g0=abs(d.x-p.x)
                    assert (d.character,p.character,d.hp,p.hp)==(2,ch,103,103),(ch,side,d,p)
                    c.save(st)
                    for stock in (0,1):
                        if sweep:
                            opts=[('late','idle',dt,at,100) for dt in (14,17,20) for at in (12,14)]
                        else:
                            spec=profile[str(stock)]
                            opts=[(a,b,*spec[a if a in ('early','late') else 'late'],spec['reach']) for a in (ROWS if task=='table' else ('early','late')) for b in (COLS if task=='table' else ('idle','retreat'))]
                        for row,reply,dt,at,reach in opts:
                            c.load(st);r[addr]=stock
                            seq=Link(row,sign,dt,at,reach)
                            d,p=pair();h,k=104,104;hurt=damage=False
                            jd=jab=jgap=head=throw=act=hdkey=0
                            for n in range(105 if sweep else 300):
                                face=1 if p.x>d.x else -1
                                x=orient(96,face) if seq.done else seq.step(d.animation,p.animation,abs(d.x-p.x),int.from_bytes(r[0x8126:0x8128],'little',signed=True)-int.from_bytes(r[0x8326:0x8328],'little',signed=True),hurt,damage,r[addr],face)
                                if x&34==34:hdkey=n+1
                                drive(x,orient(inputs(reply,n),-face))
                                d,p=pair()
                                nh,nk=read_life(r)[::-sign]
                                hurt,damage=nh<h,nk<k;h,k=nh,nk
                                if damage and not 26<=p.animation<=39:
                                    if d.animation==123:jd=n+1
                                    if d.animation==80:jab=n+1;jgap=abs(d.x-p.x)
                                    if d.animation==209:head=n+1
                                if not act and d.animation in (155,156) and 400<=p.animation<500:act=d.animation;throw=n+1
                                if sweep and (act or (seq.done and not seq.end)):break
                                if not min(h,k) or (n>=125 and not act):break
                            complete=int(bool(0<jd<jab<head<throw and act==155+stock))
                            spent=max(0,stock-r[addr])
                            utility=max(0,min(1,0.5+(h-k-3*spent)/104))
                            w.writerow([ch,ex,side,lag,desired,g0,stock,row,reply,dt,at,jd,jab,jgap,hdkey,head,throw,act,104-k,104-h,spent,complete,utility])
                file.flush()
                print('ok',ch,ex,side,flush=True)






