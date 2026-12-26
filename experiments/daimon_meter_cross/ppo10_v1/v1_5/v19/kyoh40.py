"""Offline replay of human Kyo vs v1.9, no mutation of original matches or AI."""
import sys,csv,json,itertools,ctypes,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
here=Path(__file__).resolve().parent
src=here/'human/20261227-020615'
dst=here/'audit_20261227_020615'
dst.mkdir(exist_ok=True)
from roll import face,orient,command
from probe import fighters,client,memory
from play_iori_arcade import health

def ports(c):
    for key in ("kof_env_set_p2_random_ai","kof_env_set_p2_action_ai"):
        fn=getattr(c._dll,key)
        fn.argtypes=[ctypes.c_void_p,ctypes.c_int]
        fn(c._handle,0)
def read(i):
    with (src/f'round-{i:02}.csv').open(encoding='utf8') as f:
        return [(int(r['kyo_pad']),int(r['daimon_pad']),tuple(int(r[k]) for k in 'kyo_hp daimon_hp kyo_act daimon_act kyo_x daimon_x timer_bcd daimon_stock'.split()),r['action']) for r in csv.DictReader(f)]
def basic(r,p,d):
    return (health(p.hp,r[0xA946],r[0xD946]),health(d.hp,r[0xAA46],r[0xDA46]),p.animation,d.animation,p.x,d.x,r[0xa83b],r[0x84e2])
def y(r,k):return int.from_bytes(r[k:k+2],'little',signed=True)
def extra(r):return (r[0x8446],r[0x8425],r[0x83e2],y(r,0x8126),y(r,0x8326),r[0x8246],r[0x8225])
def verify(c,r,tmp):
    pts=[]
    with (dst/'ram.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('round frame d_guard d_stop d_flags k_y d_y k_guard k_stop'.split())
        for i,n,*_ in json.loads((src/'results.json').read_text()):
            c.load(src/'opening.state');ports(c)
            for _ in range(3):c.step(0,0)
            rows=read(i)
            assert len(rows)==n
            prev=0
            for j,(x,z,expect,_) in enumerate(rows):
                c.step(x,z);p,d=fighters(r)
                a=basic(r,p,d)
                assert a==expect,(i,j+1,a,expect)
                w.writerow([i,j+1,*extra(r)])
                if p.animation==236 and prev!=236:
                    file=Path(tmp)/f'{i}-{j+1}.state'
                    c.save(file)
                    pts.append((i,j,file,extra(r)))
                prev=p.animation
            if i%10==0:print('VERIFIED',i,len(pts),flush=True)
    return pts

FREE={0,1,2,21,22,23,24,*range(26,39),45,46,47}
def keys(name,s):
    if name.startswith('AB'):return [orient(385,s),0,0]
    if name=='poke':return [33]*3
    if name=='5D':return [512]*3
    if name=='5C':return [2]*3
    return list(command({'214':'ukemi','236':'counter','623':'outer','632146':'tenchi'}[name[:-1]],name[-1],s))
def run(c,r,file,ref,j,arm,ext,num):
    c.load(file);ports(c)
    p,d=fighters(r);base=basic(r,p,d)
    assert base==ref[j][2] and extra(r)==ext
    start=face(p,d)
    guard=r[0x8446];stock=base[7];stop=r[0x8425]
    out=[];seq=[];when=None;cost=0;cross=0;block=0
    name,_,offset=arm.partition('_')
    lag=int(name[2:]) if name.startswith('AB') else int(offset or 0)
    if name=='punish':name='AB8';lag=8
    punish=None
    started=None;g0=abs(p.x-d.x)
    for k,(pad,orig,expected,_) in enumerate(ref[j+1:j+1+num],1):
        s=face(p,d)
        m=orient(64,s)
        if arm=='real':m=orig
        elif arm!='stand':
            if (when is None and k>lag and k<=21 and p.animation==236 and d.animation in FREE
                    and r[0x8425] in (0,255) and r[0x83e2]&96==0 and d.hp==base[1]):
                seq=keys(name,s);when=k;started=abs(p.x-d.x)
            if (arm=='punish' and when and not punish and k-when>=27 and k-when<=43
                    and d.animation in (0,1,2,24,29,35) and abs(p.x-d.x)<=66
                    and p.animation==236 and any(a[3]==51 for a in out) and d.hp==base[1]):
                seq=keys('632146C',s);punish=k
            if seq:m=seq.pop(0)
        c.step(pad,m)
        p,d=fighters(r);state=basic(r,p,d)
        if arm=='real':assert state==expected,(j,k,state,expected)
        if face(p,d)!=start and abs(p.x-d.x)>1 and not cross:cross=k
        now=r[0x8425]
        if 0<now<128 and (stop>=128 or now>stop) and r[0x83e2]&96==32 and 26<=d.animation<=38:block+=1
        stop=now
        guard=r[0x8446]
        if r[0x84e2]<stock:cost+=stock-r[0x84e2]
        stock=r[0x84e2]
        out.append((*state,guard,m))
        if min(state[:2])<=0:break
    first=next((k for k,x in enumerate(out,1) if x[1]<base[1]),0)
    act=list(a for a,_ in itertools.groupby(x[3] for x in out))
    t6=next((k for k,x in enumerate(out,1) if x[2]!=236),len(out)+1)
    loss6=base[1]-([base]+out)[t6-1][1]
    return [arm,g0,base[3],base[1],base[7],ext[0],when,started,len(out),first,loss6,base[1]-out[-1][1],base[0]-out[-1][0],block,int(any(51<=x[3]<=53 for x in out)),cross,cost,abs(out[-1][4]-out[-1][5]),' '.join(map(str,act)),t6,punish,int((out[-1][4]-out[-1][5])*start<0)]
def main():
    with TemporaryDirectory() as tmp,client(tmp) as c:
        ports(c);c.load(src/'opening.state');r=memory(c)
        pts=verify(c,r,tmp)
        assert len(pts)==80
        with (dst/'expanded.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow('round frame arm gap d_act hp stock reserve input_at input_gap frames hit_at loss6 loss dealt blocks roll cross cost gap_end acts end6 punish end_cross'.split())
            prev=0
            for n,(i,j,file,ext) in enumerate(pts):
                if prev!=i:rows=read(i);prev=i
                for arm in 'real stand AB0 AB4 AB8 AB10 AB12 AB16 214B 214D 214B_4 214D_4 236B_4 236D_4 623B 5D poke punish'.split():
                    w.writerow([i,j+1,*run(c,r,file,rows,j,arm,ext,90)])
                f.flush()
                if (n+1)%10==0:print('BRANCHED',n+1,flush=True)
        print('COMPLETE',flush=True)
if __name__=='__main__':main()
