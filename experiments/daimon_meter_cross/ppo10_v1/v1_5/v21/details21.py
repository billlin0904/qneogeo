"""Recover causal Bayes counts and reproduce each RNG draw and cold-prior alternative.
The counterfactual is one decision only. No claim about alternative game results.
"""
import engine18
from audit20 import PICK,OBS,SEND,waits,link,window
from freeze21 import B,R
from policy20 import *
from options20 import tables
import random,sys,csv,gzip,hashlib
def select(pi,u):
    return ROWS[min(3,int(np.searchsorted(np.cumsum(pi),u*sum(pi),side='right')))]
def examine(i,watch):
    path=B/'runs'/f'{i:04d}.json'
    gm=waits(path,watch);ch=gm['cpu'];ex=gm['ex']
    raw=path.with_suffix('.csv.gz').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==gm['trace']
    lines=gzip.decompress(raw).splitlines()[1:]
    rng=random.Random(gm['seed']+20837)
    events=[];sends=[];b=None
    for j,line in enumerate(lines):
        if b'20:' not in line and b'censor20' not in line:continue
        if b'censor20' in line:b.see(None)
        m=OBS.search(line)
        if m:
            col,n,lam=m.groups();b.see(COLS.index(col.decode()))
            assert b.total==int(n) and abs(float(lam)-b.lam)<1e-6,(i,j)
        m=PICK.search(line)
        if m:
            act,key,arm,g,lam,risk=m.groups()
            act=int(act);g=int(g);key=key.decode();arm=arm.decode()
            spec=tables()[ch,ex,act];lev,first,last,multi=facts(spec)
            key2,z=table(ch,ex,act,context(spec,g),lev)
            assert key==key2
            old=b;b=Band(z)
            cold,unused=mix(b,g,lev,first,last,multi)
            if old:adapt(b,old.c,old.mass,old.total)
            pi,r=mix(b,g,lev,first,last,multi)
            u=rng.random()
            assert abs(r-float(risk))<1e-6 and abs(b.lam-float(lam))<1e-6 and select(pi,u)==arm,(i,j,r,risk,b.lam,lam,arm,select(pi,u))
            alt=select(cold,u)
            events.append([i,j+1,act,arm,lev,int(multi),g,key,u,b.total,b.lam,r,alt,int(alt!=arm),int(abs(pi-cold).max()>1e-6),select(b.pi,u),*b.q,*pi])
        m=SEND.search(line)
        if m:
            cmd=m.group(1).decode()
            got,miss,contact,damage,cost=link(lines,j,cmd)
            pick=events[-1]
            f=pick[1]
            sign=lines[j-1].split(b',',13)
            side0=int(sign[7])-int(sign[8])
            cross=first=ongoing=0
            for n,step in enumerate(lines[j:j+46],1):
                p=step.split(b',',13)
                if n>1 and b'send20:' in step:break
                if int(p[5])==155:break
                if n>=got and got and (int(p[7])-int(p[8]))*side0<0 and not cross:cross=n
                if int(p[6])!=pick[2]:ongoing=1
                if not ongoing:first=int(sign[3])-int(p[3])
            loss,dealt=window(lines,j)
            sends.append([i,j+1,f,cmd,got,miss,contact,damage,cost,cross,first,loss,dealt])
    return events,sends
def main():
    t.set_num_threads(1)
    watch='--watch' in sys.argv
    with (R/'execution.part').open('w',newline='') as ef,(R/'decisions.part').open('w',newline='') as df:
        ew=csv.writer(ef);dw=csv.writer(df)
        ew.writerow('id frame pick_frame cmd entered miss contact damage stock_loss crossed loss_same_act loss30 dealt30'.split())
        dw.writerow('id frame act arm level multi gap key u n lambda risk prior changed distribution_changed before_ppo q_low q_pressure q_jump q_wait pi_guard pi_ab pi_heavy pi_ab_throw'.split())
        for i in range(5100):
            events,sends=examine(i,watch)
            ew.writerows(sends);dw.writerows(events)
            if (i+1)%102==0:
                ef.flush();df.flush();print('draws verified through',i+1,flush=True)
    for k in ('execution','decisions'):(R/(k+'.part')).replace(R/(k+'.csv'))
if __name__=='__main__':main()
