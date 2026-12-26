"""Real guard tests. A miss, throw or chip alone cannot certify a guard level."""
from engine18 import *
import engine18
from guard18 import contact
DIRECTIONS={'2':32,'3':160,'4':64,'6':128,'1':96}
BUTTONS={'A':1,'B':256,'C':2,'D':512,'CD':514}
FIELDS='ch ex side lag source gap act stage age gap_now dy stand crouch stand_at crouch_at'.split()
def scripts(g):
    if sys.argv[1]=='timing':
        if g<=65:
            for direction in ('2','6','3'):
                for name,b in list(BUTTONS.items())[:4]:
                    x=DIRECTIONS[direction]
                    yield direction+name+'hold',[x]*9+[x|b]*9
        if g>=60:
            for name,b in list(BUTTONS.items())[:4]:
                for dt in (14,16,18,20,22,24):
                    yield 'late'+name+str(dt),[144]*2+[0]*(dt-2)+[b]*6
                for dt in (22,26,30):
                    yield 'full'+name+str(dt),[144]*8+[0]*(dt-8)+[b]*6
        return
    if sys.argv[1]=='extra':
        for direction in ('2','3','6','4','1'):
            for name,b in list(BUTTONS.items())[:4]:
                x=DIRECTIONS[direction]
                yield direction+name+'pre',[x]*4+[x|b]*3
        for motion in ('66','22','421','646','632146','4123641236','214214','236214','6321463214'):
            for name,b in list(BUTTONS.items())[:4]:
                s=[DIRECTIONS[q] for q in motion for _ in range(2)]
                yield motion+name,s[:-1]+[s[-1]|b]*3
        return
    if g<90:
        for direction in ('','2','6','3','4'):
            for name,b in BUTTONS.items():
                if name=='CD' and direction:continue
                x=DIRECTIONS.get(direction,0)
                yield (direction or '5')+name,[x|b]*3
        if g<60:
            for motion in ('236','214','623','41236','63214','624','426','236236','2141236','2363214'):
                for name,b in list(BUTTONS.items())[:4]:
                    s=[DIRECTIONS[q] for q in motion for _ in range(2)]
                    yield motion+name,s[:-1]+[s[-1]|b]*3
    if g>60:
        for name,b in BUTTONS.items():
            for kind,seq in [('hop',[144]*2+[0]*10),('jump',[144]*7+[0]*12),('early',[144]*6+[0]*4)]:
                yield kind+name,seq+[b]*3
        if g>90:
            for motion in ('236','214','623','41236','63214'):
                for name,b in list(BUTTONS.items())[:4]:
                    s=[DIRECTIONS[q] for q in motion for _ in range(2)]
                    yield motion+name,s[:-1]+[s[-1]|b]*3

def run(c,r,net,neutral):
    shard,n=map(int,sys.argv[2:4]);tmp=Path(engine18.tmp)
    for ch,ex in roster[shard::n]:
        path=B18/'results'/f'{sys.argv[1]}-{ch:02d}-{ex}.csv'
        if path.exists():continue
        with path.with_suffix('.part').open('w',newline='') as out:
            w=csv.writer(out);w.writerow(FIELDS)
            for side in (0,1):
                sign=1-2*side
                db=0x8100+512*side;pb=0x8300-512*side
                def drive(a,b=0):c.step(b,a) if side else c.step(a,b)
                def pair():return fighters(r)[::sign]
                def gap():return abs(int.from_bytes(r[db+24:db+26],'little',signed=True)-int.from_bytes(r[pb+24:pb+26],'little',signed=True))
                def test(label,lag,restore):
                    d,p=pair()
                    start=tmp/'fork.state';c.save(start)
                    branch=start;act=p.animation;initial=abs(d.x-p.x)
                    age=0
                    for stage in range(1,13):
                        c.load(branch)
                        d,p=pair()
                        if p.animation!=act:break
                        dy=int.from_bytes(r[pb+38:pb+40],'little',signed=True)-int.from_bytes(r[db+38:db+40],'little',signed=True)
                        gap0=abs(p.x-d.x)
                        outcomes=[];times=[];saved=None
                        for posture in (64,96):
                            c.load(branch);laststop=r[db+0x125];result='miss';delta=0
                            for j in range(1,100):
                                back=64 if int.from_bytes(r[pb+24:pb+26],'little',signed=True)>int.from_bytes(r[db+24:db+26],'little',signed=True) else 128
                                drive(back|(posture&32))
                                stop=r[db+0x125];flags=r[db+0xe2]&96
                                da=int.from_bytes(r[db+114:db+116],'little')
                                pa=int.from_bytes(r[pb+114:pb+116],'little')
                                if contact(laststop,stop):
                                    if flags==32 and 26<=da<=38:result='block'
                                    elif flags==96:result='hurt'
                                    else:result='other'
                                    delta=age+j
                                    if result=='block' and saved is None and pa==act:
                                        saved=tmp/f'guard{stage%2}.state';c.save(saved);nextage=delta
                                    break
                                laststop=stop
                                if pa!=act or da>=250:break
                            outcomes.append(result);times.append(delta)
                        if stage==1 or any(times):
                            w.writerow([ch,ex,side,lag,label,initial,act,stage,age,gap0,dy,*outcomes,*times])
                        if not saved:break
                        branch=saved;age=nextage
                    if restore:c.load(start)
                for lag in range(107,124):
                    setup(c,r,side,lag,ch,ex)
                    r[0x8471-side*512]=1-side
                    for _ in range(70):drive(0)
                    d,p=pair()
                    # Several alternate forms have a looping idle ACT 79.
                    if d.hp==p.hp==103 and d.animation<25 and (p.animation<25 or p.animation==79):break
                else:raise RuntimeError(('opening',ch,ex,side))
                r[pb+0x1e2]=3
                anchor=tmp/'neutral.state';c.save(anchor)
                st=tmp/'ready.state'
                for target in ({'extra':(46,82),'timing':(38,61,95,130)}.get(sys.argv[1],(45,76,113))):
                    c.load(anchor)
                    for j in range(65):
                        d,p=pair()
                        if abs(abs(d.x-p.x)-target)<=3:break
                        drive(orient(128 if abs(d.x-p.x)>target else 64,1 if p.x>d.x else -1))
                    for _ in range(17):drive(0)
                    d,p=pair();c.save(st)
                    face0=1 if d.x>p.x else -1
                    seen=set()
                    for label,seq in scripts(target):
                        c.load(st)
                        for ix in range(len(seq)+9):
                            drive(32,orient(seq[ix],face0) if ix<len(seq) else 0)
                            act=int.from_bytes(r[pb+114:pb+116],'little')
                            if 80<=act<250:
                                if act not in seen or sys.argv[1]=='timing':test(label,lag,False);seen.add(act)
                                break
                # Independent Level 8 attacks, including specials missed by the scripts.
                for lag in ((100,105,125,131,139,145) if sys.argv[1]=='scan' else ()):
                    setup(c,r,side,lag,ch,ex);last=-1
                    for t0 in range(1800):
                        d,p=pair()
                        if p.animation!=last and 80<=p.animation<250 and (d.animation in (0,1,2,21,22,23,45,46,47) or 26<=d.animation<=38) and r[db+0x125] in (0,255):
                            test('CPU'+str(t0),lag,True)
                        last=p.animation
                        dist=abs(p.x-d.x)
                        key=128 if dist>85 and p.animation<80 else 32 if dist<51 and t0%90<20 else 64 if lag%2==0 or t0%80<32 else 96
                        drive(orient(key,1 if p.x>d.x else -1))
                        if min(read_life(r))==0:break
                print('measured',ch,ex,side,flush=True)
        path.with_suffix('.part').replace(path)
if __name__=='__main__':launch(run)
