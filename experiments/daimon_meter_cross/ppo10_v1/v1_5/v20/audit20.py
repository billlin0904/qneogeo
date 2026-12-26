"""Verify matched openings and all traces. Record actual (not requested) moves separately."""
from freeze20 import *
from audit18 import checked,FORMS
import csv,json,time,re
from collections import Counter
from itertools import zip_longest
PICK=re.compile(rb'pick20:(\d+):([^:]+):(\w+):(\d+):([\d.]+):([\d.]+)')
OBS=re.compile(rb'obs20:(\w+):(\d+):([\d.]+)')
SEND=re.compile(rb'send20:(\w+)')
def waits(p,watch):
    deadline=time.time()+2400
    while watch and not p.exists():
        if time.time()>deadline:raise TimeoutError(p)
        time.sleep(2)
    for retry in range(8):
        try:return json.loads(p.read_bytes())
        except PermissionError:
            time.sleep(.5)
    raise PermissionError(p)

def stats(rows):
    hit=miss=jab=interrupted=dealt=0
    prev=0;hp=opp=104;old=b''
    for line in rows:
        _,_,a,h,o,d,p,_=line.split(b',',7)
        if d!=prev:
            if d==b'155':hit+=1
            if d==b'194':miss+=1
        if a==b'block_2a' and old!=a:jab+=1
        if a in (b'block_2a',b'block_2a_stop') and d==b'80':
            if int(h)<hp:interrupted+=1
            if int(o)<opp:dealt+=1
        prev=d;old=a;hp=int(h);opp=int(o)
    return dict(grab=hit,miss=miss,jab=jab,jab_damage_events=dealt,stuffed=interrupted)
def window(rows,j,duration=30):
    h,o=map(int,rows[j-1].split(b',',5)[3:5]) if j else (104,104)
    x,y=map(int,rows[min(j+duration,len(rows))-1].split(b',',5)[3:5])
    return h-x,o-y
def link(rows,j,cmd):
    # 214D passes through ACT 133 before the heavy ACT 135. Do not reuse AB's 12f cutoff.
    block=rows[j:j+{'6AB':12,'214D':36,'punish':90}[cmd]]
    entered=miss=contact=damage=cost=0
    f0=rows[j-1].split(b',',13) if j else None
    hp=int(f0[4]) if f0 else 104
    for dt,line in enumerate(block,1):
        z=line.split(b',',13);act=int(z[5])
        if cmd!='punish':
            if cmd=='214D' and dt>1 and b'send20:' in line:break
            if act==(51 if cmd=='6AB' else 135):
                entered=dt
                if f0:cost=int(int(f0[10])>int(z[10]))
                break
        else:
            if act==194 and not entered:miss=dt;break
            if not entered and dt>24:break
            if act==155:
                if not entered:entered=dt
                if 400<=int(z[6])<500:contact=1
                if contact and int(z[4])<hp:damage=1
            elif entered:break
        hp=int(z[4])
    return entered,miss,contact,damage,cost
def first_delta(a,b):
    for j,(x,y) in enumerate(zip(a,b)):
        if x==y:continue
        if x.split(b',',2)[1]!=y.split(b',',2)[1]:
            return j
        assert x.split(b',',3)[3].split(b',',10)[:10]==y.split(b',',3)[3].split(b',',10)[:10],('pre divergence',j)
    assert len(a)==len(b)
    return None
def audit(i,ref,watch,spec):
    path=B/'runs'/f'{i:04d}.json'
    v=waits(path,watch)
    oldp=REF/'runs'/path.name
    u=waits(oldp,False)
    for k in ('id','cpu','ex','side','lag','seed','sha'):assert u[k]==v[k],(i,k)
    for k,x in u.items():assert str(x)==ref[k],(i,k,x,ref[k])
    r,c=divmod(i,102);ix,side=divmod(c,2)
    assert (v['id'],v['cpu'],v['ex'],v['side'],v['seed'],v['lag'])==(i,*FORMS[ix],side,170000+r,150+r)
    a,b=checked(oldp,u),checked(path,v)
    j=first_delta(a,b)
    fields={'v19':u['outcome'],'old_hp':u['hp'],'old_opp':u['opp'],'old_frames':len(a),
            'clock_end':int(min(v['hp'],v['opp'])>0),'old_clock':int(min(u['hp'],u['opp'])>0),
            'first':0,'a19':'','a20':'','first_p':-1,'old_loss':0,'old_deal':0,'new_loss':0,'new_deal':0}
    if j is not None:
        l,x=window(a,j);m,y=window(b,j)
        fields.update(first=j+1,a19=a[j].split(b',',3)[2].decode(),a20=b[j].split(b',',3)[2].decode(),
                      first_p=int(b[j-1].split(b',',7)[6]) if j else -1,
                      old_loss=l,old_deal=x,new_loss=m,new_deal=y)
    fields.update({'old_'+k:v1 for k,v1 in stats(a).items()});fields.update(stats(b))
    pick=[];sends=[];observations=[]
    prev=-1;c=Counter()
    for j,line in enumerate(b):
        if b'20:' not in line and b'censor20' not in line:continue
        if b'delay20:2a' in line:c['delay']+=1
        if b'skip20:tenchi' in line:c['skip']+=1
        if b'stop20:' in line:c['brake']+=1
        if b'censor20' in line:c['censor']+=1
        for m in OBS.finditer(line):
            col,n,lam=m.groups()
            observations.append([i,j+1,col.decode(),int(n),float(lam)])
        m=PICK.search(line)
        if m:
            act,key,arm,g,lam,risk=m.groups()
            key=key.decode();act=int(act);g=int(g);arm=arm.decode()
            assert j>0 and float(risk)<=.040001
            pre=b[j-1].split(b',',13)
            assert int(pre[6])==act and abs(int(pre[7])-int(pre[8]))==g
            is_multi=max(spec[(v['cpu'],v['ex'],act)])>1
            pbefore=j if j else 0
            loss,dealt=window(b,j)
            pick.append([i,j+1,act,key,arm,g,float(lam),float(risk),int(is_multi),int(key[0].isdigit()),loss,dealt])
            prev=j
        m=SEND.search(line)
        if m:
            cmd=m.group(1).decode()
            assert prev>=0 and (cmd=='punish' and pick[-1][4]=='ab_throw' or
                    cmd=='6AB' and pick[-1][4] in ('ab','ab_throw') or
                    cmd=='214D' and pick[-1][4]=='heavy')
            sends.append([i,j+1,prev+1,cmd,*link(b,j,cmd)])
    assert len(observations)+c['censor']<=len(pick)
    fields.update({k:c[k] for k in 'delay skip brake censor'.split()})
    fields.update(picks=len(pick),observations=len(observations),adapted=sum(r[6]>0 for r in pick))
    return dict(**v,**fields),pick,sends,observations
def main(watch):
    check()
    with (REF/'results/games.csv').open(encoding='utf-8-sig') as f:refs=list(csv.DictReader(f))
    assert len(refs)==5100
    spec={}
    for key in json.loads((B.parent/'v18/defense18.json').read_bytes()):
        ch,ex,act,stage=map(int,key.split(','))
        spec.setdefault((ch,ex,act),[]).append(stage)
    tables={'games':None,'picks':'id frame act key arm gap lambda risk multi exact loss30 dealt30',
            'sends':'id frame pick_frame cmd entered miss contact damage stock_loss',
            'observations':'id frame col n lambda'}
    files={k:(R/(k+'.part')).open('w',newline='') for k in tables}
    try:
        writers={k:csv.writer(f) for k,f in files.items() if k!='games'}
        for k,w in writers.items():w.writerow(tables[k].split())
        for i,ref in enumerate(refs):
            rec,p,s,o=audit(i,ref,watch,spec)
            if not i:
                gw=csv.DictWriter(files['games'],fieldnames=list(rec));gw.writeheader()
            gw.writerow(rec)
            for k,v in zip(('picks','sends','observations'),(p,s,o)):writers[k].writerows(v)
            if (i+1)%102==0:
                for f in files.values():f.flush()
                print('verified',i+1,flush=True)
        check()
    finally:
        for f in files.values():f.close()
    for k in files:(R/(k+'.part')).replace(R/(k+'.csv'))
    print('AUDIT COMPLETE',flush=True)
if __name__=='__main__':main('--watch' in sys.argv)
