"""Read-only replay of the two marks. The CPU is unmodified unless a response script is named."""
import engine18 as eng
from probe import fighters
from aes_hp import read_life
from roll import orient
from moves import command
from pathlib import Path
from collections import Counter
import csv,sys,hashlib,json
B=Path(__file__).resolve().parent
SRC=B.parent/'show/chizuru21-20261227-034753'
MARKS=[(1,1785,1732,1791),(2,664,655,705)]
cols='daimon_hp chizuru_hp daimon_act chizuru_act daimon_x chizuru_x daimon_stop daimon_contact'.split()
def now(r):
    d,p=fighters(r)
    h,k=read_life(r)
    return k,h,d.animation,p.animation,d.x,p.x,r[0x8225],r[0x81e2]&96
def write(name,x):
    with (B/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(x[0]));w.writeheader();w.writerows(x)
def read():
    with (SRC/'frames.csv').open(encoding='utf-8') as f:
        a=[{} for _ in range(11)]
        for z in csv.DictReader(f):
            a[int(z['round'])][int(z['frame'])]=z
        return a
def setup(c,r,i,start,end,rows):
    c.load(SRC/f'{149+i}.state')
    assert (r[0x8170],r[0x8370],r[0x8471])==(2,15,129)
    for f in range(1,end+1):
        z=rows[f];c.step(int(z['daimon_pad']),0)
        assert now(r)==tuple(int(z[k]) for k in cols),(i,f,now(r),z)
        if f==start-1:
            path=Path(eng.tmp)/f's{i}.state'
            c.save(path)
            sha=hashlib.sha256(bytes(r)).hexdigest()
    c.load(path)
    assert hashlib.sha256(bytes(r)).hexdigest()==sha
    return path,sha
def seqs(s):
    return {**{k:[orient(m,s)]*3 for k,m in [('2A',33),('2B',288),('5A',1),('5C',2),('3C',162),('5D',512),('2D',544),('jump',16)]},
            **{k:list(command(key,b,s,hold=h,press=3)) for k,key,b,h in
                [('T1','tenchi','C',1),('T2','tenchi','C',2),('T1A','tenchi','A',1),('stump','stump','C',1),('outer','outer','B',1)]},
            'dashT':[orient(x,s) for x in [128,0,128,128,128]]+list(command('tenchi','C',s,hold=1,press=3))}
def opp(kind,k,s):
    if kind=='cpu':return 0
    return orient({'neutral':0,'SG':64,'CG':96,'jump':16,'A':int(k%2==0),'2B':32+256*int(k%2==0),'AB':257*int(k%2==0),'walk':128,'throw':128+2*int(k%2==0)}[kind],-s)
def step(c,r,x,y,kind):
    if kind!='cpu':r[0x8471]=1
    c.step(x,y)
    assert r[0x8471]==(129 if kind=='cpu' else 1)
def trial(c,r,seq,kind,s,t,length=52):
    start=now(r);buff=[]
    for i in range(length):
        x=seq[i] if i<len(seq) else orient(96,s)
        y=opp(kind,i,s)
        step(c,r,x,y,kind)
        k,h,d,p,dx,px,stop,flag=now(r)
        buff.append(dict(f=t+i,x=x,y=y,hp=k,opp=h,d=d,p=p,g=abs(dx-px),dx=dx,px=px,stop=stop,flag=flag,pflag=r[0x83e2]&96,pstop=r[0x8425]))
    return start,buff
def stats(start,buff):
    def first(func):
        return next((z['f'] for z in buff if func(z)),0)
    dmg=first(lambda z:z['opp']<start[1])
    hurt=first(lambda z:z['hp']<start[0])
    thrown=first(lambda z:400<=z['d']<500)
    grip=first(lambda z:400<=z['p']<500 and 150<=z['d']<194)
    block=first(lambda z:z['pflag']==32 and 26<=z['p']<=38)
    start_at=first(lambda z:80<=z['d']<250)
    outcome=next((z['d'] for z in buff if z['f']==start_at),0)
    on=next((z for z in buff if z['f']==dmg),{})
    return dict(gap=abs(start[4]-start[5]),start_act=start[3],act=outcome,act_frame=start_at,
        grip=grip,dmg=dmg,block=block,hurt=hurt,thrown=thrown,deal=start[1]-buff[-1]['opp'],lost=start[0]-buff[-1]['hp'],
        d_hit=on.get('d',0),p_hit=on.get('p',0))
def run(c,r,net,neutral):
    logs=read();tr=[];checks=[]
    for i,mark,start,end in MARKS:
        rows=logs[i];path,sha=setup(c,r,i,start,end+50,rows)
        checks.append(dict(round=i,mark=mark,first=start,last=end+50,sha=sha))
        tick=Path(eng.tmp)/'tick.state'
        for t in range(start,end+1):
            c.save(tick)
            d,p=fighters(r);s=1 if d.x<p.x else -1
            for name,seq in seqs(s).items():
                if name=='jump':continue
                c.load(tick)
                pair=trial(c,r,seq,'cpu',s,t,60)
                tr.append(dict(round=i,mark=mark,start=t,move=name,**stats(*pair)))
            c.load(tick);c.step(int(rows[t]['daimon_pad']),0)
            assert now(r)==tuple(int(rows[t][k]) for k in cols)
        print('done',i,len(tr),flush=True)
    write('prefix.csv',checks);write('cpu.csv',tr)
if __name__=='__main__':eng.launch(run)
