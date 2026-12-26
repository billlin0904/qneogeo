"""At fresh observed enemy ACTs, branch with the original prefix, never look up a future key."""
from lab import *
TARGET={99,108,141,160,169,170,179}
READY={0,1,2,21,22,23,45,46,47}|set(range(26,39))
def run(c,r,net,neutral_net):
    with (SRC/'frames.csv').open() as f:
        logs={i:list(group) for i,group in itertools.groupby(csv.DictReader(f),lambda z:int(z['round']))}
    all_cases=[];forks=[];follow=[];events=[]
    for i,rows in logs.items():
        c.load(SRC/f'{149+i}.state')
        assert (r[0x8170],r[0x8370],r[0x8471])==(2,15,129)
        prior=-1;evt=None
        for t,z in enumerate(rows,1):
            c.step(int(z['daimon_pad']),0)
            a,b,d,p,u,v,stop,flag=now(r)
            assert (a,b,d,p,u,v,stop,flag)==tuple(int(z[k]) for k in cols),(i,t)
            g=abs(u-v)
            if p!=prior and p in TARGET:
                evt=dict(game=i,seen=t,act=p,first_gap=g,first_self=d)
                events.append(evt)
            prior=p
            if not evt:continue
            p0=evt['act'];dt=t-evt['seen']
            if p not in {141:(141,142,143,149,152),160:(160,161,168),170:(170,171),179:(179,181)}.get(p0,(p0,)):
                evt=None;continue
            if dt%4 or dt>44 or d not in READY or min(a,b)<=0 or g>240 or (0<stop<100):continue
            snap=save(c,r,'tick')
            head=dict(**evt,age=dt,start=t+1,at=p,own_act=d,already_guard=int(flag==32 and 26<=d<=38),sha=snap[1])
            for hold in (1,2):
                restore(c,r,snap)
                out,_=play(c,r,'cpu',hold,length=96)
                row=dict(**head,**out)
                all_cases.append(row)
                if not out['clean']:continue
                for mode in ('SG','CG','jump','AB'):
                    restore(c,r,snap)
                    branch,_=play(c,r,mode,hold,length=96)
                    forks.append(dict(**head,**branch))
            restore(c,r,snap)
        print('done',i,len(all_cases),len(forks),flush=True)
        write('replay.csv',all_cases)
        if forks:write('defend.csv',forks)
        write('events.csv',events)
if __name__=='__main__':eng.launch(run)
