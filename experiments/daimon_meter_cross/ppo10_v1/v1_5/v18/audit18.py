"""Pair all games, verify immutable reference, attribute only the first changed input."""
from build18 import B,R,FORMS
from pathlib import Path
import hashlib,csv,gzip,json,time,sys,re
from collections import Counter
REF=B.parent/'v17'
def digest(data):return hashlib.sha256(data).hexdigest()
def frozen():
    for line in (R/'frozen.txt').read_text().splitlines():
        sha,name=line.split('  ',1)
        assert digest((B/name).read_bytes())==sha.lower(),name
    roots={'project':B.parents[4],'lab':Path('F:/Source/KOF98-Vision-Lab'),
           'session':Path('C:/Users/User/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293'),
           'fbconfig':Path('F:/Source/qneogeo-ppo-review')}
    inv=json.loads((REF/'results'/'imports-new.json').read_bytes())
    for k,v in inv.items():
        root,path=k.split('/',1)
        assert digest((roots[root]/path).read_bytes())==v,k
    print('reference dependencies match:',len(inv),flush=True)
def checked(path,rec):
    file=path.with_suffix('.csv.gz')
    raw=file.read_bytes()
    assert digest(raw)==rec['trace']
    lines=gzip.decompress(raw).splitlines()
    assert lines[0].startswith(b'frame,pad,action,hp,opp,')
    rows=lines[1:]
    assert len(rows)==rec['frames'] and all(line.startswith(str(n).encode()+b',') for n,line in enumerate(rows,1))
    end=rows[-1].split(b',',13);h,o=map(int,end[3:5])
    assert (h,o)==(rec['hp'],rec['opp']) and (min(h,o)==0 or int(end[12])==0)
    assert rec['outcome']==('W' if h>o else 'L' if h<o else 'D')
    if h<=o:assert path.with_suffix('.state').stat().st_size>100000
    return rows
def hp_at(rows,n):
    return int(rows[min(len(rows)-1,n)].split(b',',5)[3]) if n>=0 else 104
def exposure(rows,j,act):
    end=j
    while end+1<len(rows) and end-j<44 and int(rows[end].split(b',',7)[6])==act:
        end+=1
    return hp_at(rows,j-1)-hp_at(rows,end)
def audit(i,ref,wait):
    path=B/'runs'/f'{i:04d}.json'
    while wait and not path.exists():time.sleep(1)
    z=json.loads(path.read_bytes());op=REF/'runs'/'new'/path.name
    old=json.loads(op.read_bytes())
    for k in ('id','cpu','ex','side','seed','lag','sha'):assert z[k]==old[k] and str(z[k])==ref[k],(k,i)
    for k,v in old.items():assert str(v)==ref[k],(k,i)
    rep,u=divmod(i,102);ix,side=divmod(u,2)
    assert (z['id'],z['cpu'],z['ex'],z['side'],z['seed'],z['lag'])==(i,*FORMS[ix],side,170000+rep,150+rep)
    a,b=checked(op,old),checked(path,z)
    evs=[];freq=Counter()
    for j,line in enumerate(b):
        if b'guard18:' not in line:continue
        m=re.search(rb'guard18:(\d+):(\d+):(\d+):(low|mid):(\d+):(\d+)',line)
        assert m,(i,j)
        p,stage,age,typ,x,y=m.groups()
        p,stage,age,x,y=map(int,(p,stage,age,x,y));typ=typ.decode()
        assert x!=y and y==(64 if typ=='mid' else 96)
        if j:assert int(b[j-1].split(b',',7)[6])==p
        freq[typ]+=1;freq['follow']+=int(stage>1)
        evs.append([i,z['cpu'],z['ex'],side,j+1,p,stage,age,typ,x,y])
    f=act=stage=da=db=0;typ=''
    if not evs:assert a==b,('unexpected divergence',i)
    else:
        _,_,_,_,f,act,stage,_,typ,_,_=evs[0]
        j=f-1
        assert a[:j]==b[:j] and a[j].split(b',',2)[1]!=b[j].split(b',',2)[1],('first delta',i,j)
        da,db=exposure(a,j,act),exposure(b,j,act)
    extra=dict(v17=old['outcome'],old_hp=old['hp'],old_opp=old['opp'],old_frames=old['frames'],
               clock_end=int(min(z['hp'],z['opp'])>0),mid=freq['mid'],low=freq['low'],follow=freq['follow'],
               first=f,first_act=act,first_stage=stage,first_type=typ,old_cost=da,new_cost=db)
    return dict(**z,**extra),evs
def main(wait=False):
    frozen()
    with (REF/'results'/'games_new.csv').open(encoding='utf-8-sig') as inp:refs=list(csv.DictReader(inp))
    assert len(refs)==5100
    with (R/'games.part').open('w',newline='') as gf,(R/'interventions.part').open('w',newline='') as ef:
        ew=csv.writer(ef);ew.writerow('id cpu ex side frame act stage age level from_relative to_relative'.split())
        for i,ref in enumerate(refs):
            rec,events=audit(i,ref,wait)
            if not i:gw=csv.DictWriter(gf,fieldnames=list(rec));gw.writeheader()
            gw.writerow(rec);ew.writerows(events)
            if i%250==249:print('verified',i+1,flush=True);gf.flush();ef.flush()
    frozen()
    for name in ('games','interventions'):(R/(name+'.part')).replace(R/(name+'.csv'))
    print('verified all 5100',flush=True)
if __name__=='__main__':main('--wait' in sys.argv)
