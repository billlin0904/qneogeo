"""Exact v1.9 prefix reconstruction. Intervene once, replay the human's original inputs."""
import engine18
from engine18 import *
from kyoh40 import ports,read,basic,src,client,memory
from live21 import Live as New
from live19 import Live as Old
ROOT=Path(__file__).resolve().parent
from copy import deepcopy,copy
from collections import defaultdict

def act(b,e,game,neut,rng):
    game.observe(e,b.events)
    return b.pad(e,lambda:game.choose(neut,e,rng,b.events)) or 0

def play(e,c,y,x):
    s=face(e.p,e.d)
    c.step(y,x)
    e.p,e.d=fighters(e.r)
    e.hist.append(e.frame(orient(x,s)))
    return basic(e.r,e.p,e.d)

def points(rows):
    result=defaultdict(list)
    for j,(_,_,(_,hp,p,d,*_),name) in enumerate(rows):
        if not j:continue
        _,_,(_,prev,pp,dd,*_),a=rows[j-1]
        if p==236 and pp!=236:result[j+1].append(('6B',j))
        if name=='block_2a' and a!=name:result[j].append(('jab',j))
        if d in (155,194) and dd!=d:result[max(1,j-10)].append(('throw',j))
    return result

def metrics(kind,start,x,r):
    pre=x[2]
    base=pre[1]
    hp,opp=base,pre[0]
    losses=loss6=hits=jabs=roll=heavy=grab=miss=real=cross=finish=0
    d0=pre[3];open6=True
    side=pre[4]-pre[5]
    first=''
    for i,(_,m,tup,a) in enumerate(r,1):
        k,h,p,d,kx,dx,*_=tup
        delta=hp-h
        if i<=16:
            jabs+=int(delta>0 and p==97 and d==80 and a in ('block_2a','block_2a_stop'))
        if i<=30:
            losses+=delta
            hits+=opp-k
        if not grab and i<=65 and (kx-dx)*side<0:cross=1
        if p!=236:open6=False
        if open6:loss6+=delta
        if i<=65:
            roll|=int(d==51 and d0!=51)
            heavy|=int(d==135 and d0!=135)
        if i<= (80 if kind=='6B' else 26):
            if d==155 and d0!=155:grab=i
            if d==194 and d0!=194:miss=i
            if grab and d==155 and 400<=p<500:real=1
        if real and d==155 and opp>k:finish=1
        if not first and a.startswith('v20_'):first=a
        hp,opp,d0=h,k,d
    return dict(n=len(r),loss6=loss6,loss30=losses,dealt30=hits,jab_stuffed=jabs,roll=roll,heavy=heavy,grab=grab,miss=miss,caught=real,damage_throw=finish,cross=cross,first=first)

@t.inference_mode()
def main():
    t.set_num_threads(1)
    net=ChainPolicy();net.load_state_dict(t.load(out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
    net.eval();neut=load_new();game=Neutral();belief=Belief()
    prefix=int(sys.argv[1]) if len(sys.argv)>1 and sys.argv[1].isdigit() else 40
    saved=ROOT/('human' if prefix==40 else 'pilot40');saved.mkdir(exist_ok=True)
    count=matches=0
    with TemporaryDirectory() as tmp,client(tmp) as c,(saved/'replay.csv').open('w',newline='') as of,(saved/'paired.csv').open('w',newline='') as pf,gzip.open(saved/'branches.csv.gz','wt',newline='') as tf:
        tw=csv.writer(tf);tw.writerow('round kind point frame kyo_pad daimon_pad kyo_hp daimon_hp kyo_act daimon_act kyo_x daimon_x timer_bcd stock action events'.split())
        ow=csv.writer(of);ow.writerow('round frames state_exact pad_exact action_exact forks'.split())
        pw=None;ports(c);c.load(src/'opening.state');ram=memory(c)
        for i in range(1,prefix+1):
            rows=read(i)
            c.load(src/'opening.state');ports(c)
            for _ in range(3):c.step(0,0)
            e=Arena(c);e.p,e.d=fighters(ram);e.r=ram
            e.hist=collections.deque([e.frame(0)]*40,maxlen=40)
            e.prev=False;e.block=e.tries=e.capture=e.damage=e.taken=e.hit=e.chip=e.f=0
            e.delay=0;e.enemy='guard'
            rng=random.Random(9823+i)
            bot=Old(net,9823+i,belief);bot.pursuit=None
            game.pending=game.new.pending=game.old.pending=None
            tests=points(rows);pads=names=n=0
            for j,(y,z,expected,a) in enumerate(rows):
                for kind,target in tests.get(j,()):
                    state=Path(tmp)/'at.state';c.save(state)
                    before=bytes(ram)
                    clone=copy(e);clone.hist=e.hist.copy()
                    alt,other,randoms=deepcopy((bot,game,rng))
                    alt.__class__=New
                    alt.install20((9823+i)*10000+j)
                    path=[];start=len(alt.events)
                    for t0,(m,_,_,_) in enumerate(rows[j:j+(220 if kind=='6B' else 40)],j+1):
                        idx=len(alt.events)
                        button=act(alt,clone,other,neut,randoms)
                        result=play(clone,c,m,button)
                        path.append((m,button,result,alt.action or ''))
                        tw.writerow((i,kind,target+1,t0,m,button,*result,alt.action,alt.events[idx:]))
                        if min(result[:2])==0 or ram[0xa83a]==ram[0xa83b]==0:break
                    c.load(state);ports(c);e.p,e.d=fighters(ram)
                    assert basic(ram,e.p,e.d)==rows[j-1][2],(i,j)
                    rec=dict(round=i,kind=kind,point=target+1,start=j+1,gap=abs(e.p.x-e.d.x),act=rows[target][2][3],sha=hashlib.sha256(before).hexdigest(),seed=(9823+i)*10000+j)
                    for label,part in [('old',rows[j:j+(220 if kind=='6B' else 40)]),('new',path)]:
                        rec.update({label+'_'+k:v for k,v in metrics(kind,j,rows[j-1],part).items()})
                    rec['events']=str([s for s in alt.events[start:] if '20:' in s or '21:' in s])
                    if not pw:pw=csv.DictWriter(pf,fieldnames=list(rec));pw.writeheader()
                    pw.writerow(rec);n+=1
                x=act(bot,e,game,neut,rng)
                pads+=x==z;names+=bot.action==a
                if x!=z and pads==j:print('pad diff',i,j+1,x,z,bot.action,a)
                v=play(e,c,y,z)
                assert v==expected,(i,j+1,v,expected)
            ow.writerow([i,len(rows),len(rows),pads,names,n]);of.flush();pf.flush()
            count+=len(rows);matches+=pads
            print('round',i,'frames',len(rows),'pads',pads,names,'forks',n,flush=True)
    print('TOTAL',count,matches)
    if prefix==40:assert count==75438 and matches==count
if __name__=='__main__':main()
