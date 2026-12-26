"""Paired integrity checks on reference and v1.9, including the first actual input delta."""
from pathlib import Path
from audit18 import checked,frozen,exposure,FORMS
import json,time,re,csv,sys,hashlib
B=Path(__file__).resolve().parent
R=B/'results'
REF=B.parent/'v18'
def verify():
    frozen()
    lines=(R/'frozen.txt').read_text(encoding='utf-8-sig').splitlines()
    for line in lines:
        sha,file=line.split('  ',1)
        assert hashlib.sha256((B/file).read_bytes()).hexdigest()==sha.lower(),file
    print('v19 & v18 hashes checked',len(lines),flush=True)

def audit(i,ref,wait):
    path=B/'runs'/f'{i:04d}.json'
    while wait and not path.exists():time.sleep(1)
    op=REF/'runs'/path.name
    old=json.loads(op.read_bytes());z=json.loads(path.read_bytes())
    for k in ('id','cpu','ex','side','seed','lag','sha'):assert z[k]==old[k],(k,i)
    for k,v in old.items():assert str(v)==ref[k],(k,i)
    rep,u=divmod(i,102);ix,side=divmod(u,2)
    assert (z['id'],z['cpu'],z['ex'],z['side'],z['seed'],z['lag'])==(i,*FORMS[ix],side,170000+rep,150+rep)
    a,b=checked(op,old),checked(path,z)
    evs=[];ticks=0
    for j,line in enumerate(b):
        if b'cross19' not in line:continue
        if line.split(b',',3)[2]==b'cross19':ticks+=1
        if b'cross19:' not in line:continue
        m=re.search(rb'cross19:(\d+):(\d+):(\d+):(-?\d+):(-?\d+):(-?\d+):(\d+):(\d+)',line)
        assert m,(i,j)
        p,opt,dt,sign,x,y,fr,to=map(int,m.groups())
        assert j>0 and int(line.split(b',',2)[1])==to and to!=fr
        prev=b[j-1].split(b',',13)
        assert (int(prev[6]),int(prev[8])-int(prev[7]),int(prev[9]))==(p,x,y)
        assert to==(128 if sign>0 else 64) and dt>=opt-1
        evs.append([i,z['cpu'],z['ex'],side,j+1,p,opt,dt,sign,x,y,fr,to,prev[2].decode()])
    f=act=da=db=0
    if not evs:assert a==b,('unexpected divergence',i)
    else:
        f,act=evs[0][4:6]
        j=f-1
        assert a[:j]==b[:j] and int(a[j].split(b',',2)[1])==evs[0][11],('first delta',i,j)
        da,db=exposure(a,j,act),exposure(b,j,act)
    extra=dict(v18=old['outcome'],old_hp=old['hp'],old_opp=old['opp'],old_frames=old['frames'],
               clock_end=int(min(z['hp'],z['opp'])>0),changes=len(evs),changed_ticks=ticks,
               first=f,first_act=act,old_cost=da,new_cost=db)
    return dict(**z,**extra),evs

def main(wait=False):
    verify()
    with (REF/'results'/'games.csv').open(encoding='utf-8-sig') as inp:refs=list(csv.DictReader(inp))
    assert len(refs)==5100
    with (R/'games.part').open('w',newline='') as gf,(R/'interventions.part').open('w',newline='') as ef:
        ew=csv.writer(ef);ew.writerow('id cpu ex side frame act option dt sign x y previous_pad new_pad prior_action'.split())
        for i,ref in enumerate(refs):
            for retry in range(10):
                try:
                    rec,events=audit(i,ref,wait)
                    break
                except PermissionError:
                    if retry==9:raise
                    time.sleep(.3*(retry+1))
            if not i:gw=csv.DictWriter(gf,fieldnames=list(rec));gw.writeheader()
            gw.writerow(rec);ew.writerows(events)
            if i%100==99:print('verified',i+1,flush=True);gf.flush();ef.flush()
    verify()
    for name in ('games','interventions'):(R/(name+'.part')).replace(R/(name+'.csv'))
    print('verified all 5100',flush=True)
if __name__=='__main__':main('--wait' in sys.argv)
