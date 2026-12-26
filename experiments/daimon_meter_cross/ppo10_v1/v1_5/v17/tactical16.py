"""Counter PPO overlay, called before the frozen v1.5-special controller."""
from policy16 import *
from base12 import Band
from roll import face,orient
from wave_guard import FLIGHT
import random

def choose_band(b,ctx,stock,moves,u):
    # PPO can move a mixed strategy, never violate the original per-column budget.
    x=encode(ctx,stock,b.q,moves,b.m)
    with t.inference_mode():
        pp=trained()(t.from_numpy(x)[None])[0].probs[0].numpy()[[ACT.index(m) for m in moves]].astype(float)
    pp/=pp.sum()
    proposed=.60*b.pi+.40*pp
    cost=max(0,float(max((b.n-proposed)@b.m)))
    mix=min(1.,.04/max(1e-12,cost))
    probs=b.n+mix*(proposed-b.n)
    loss=max(0,float(max((b.n-probs)@b.m)))
    assert loss<=.040001 and abs(probs.sum()-1)<1e-6
    def pick(p):return moves[min(len(moves)-1,int(np.searchsorted(np.cumsum(p),u,side='right')))]
    return pick(probs),pick(b.pi),pick(b.n),loss,probs

def classify(ctx,p,age,ch):
    # Only observed actions. No CPU pad or future commands.
    if p>=250:return 'censored'
    if ctx in ('air','wallair'):
        if p in (116,122):return 'C'
        if p in (117,123):return 'D'
        if p==10:return 'empty'
        return
    if ctx=='wave':
        if p in FLIGHT.get(ch,{}):return 'light' if p==min(FLIGHT[ch]) else 'heavy'
        return
    if ctx=='gap':
        if p in ((145,147) if ch==27 else (158,159,160)):return 'chain' if age<=32 else 'delay'
        if p in (0,1,2,21,22,23,29,35) and age>=34:return 'stop'
        if age>36 and p>=80:return 'restart'
        return
    if ctx=='whiff' and p==108:return
    if p in (3,4,7,8,11,12,15,16,17,18):return 'jump'
    if p in (51,52,53,54):return 'roll'
    if p in (80,81,88,89):return 'jab'
    if p in (107,108,109):return 'lateD' if age>=70 else 'heavy'
    if p in (21,22,23,35,36,37):
        if p in (21,22,23) and ctx=='wall' and age>=4:return 'crouch'
        if p>=35 or age>=5:return 'low'
    if p in (2,29,30,31) and age>=3:return {'near':'high','whiff':'back'}.get(ctx,'stand')
    if ctx=='near' and age>=70 and 128<=p<210:return 'lateGrab'

class Tactical:
    def __init__(self,live):
        self.rng=random.Random(live.clark_seed+16000)
        if not hasattr(live.belief,'counter16'):live.belief.counter16={}
        self.bands=live.belief.counter16
        self.t=0;self.cool=0;self.reserve=None;self.watch=None
        self.last='';self.net=None
        self.clear()
    def clear(self):
        self.seq=[];self.delay=0;self.move=None;self.until=0;self.armed=False
    def observe(self,live,e):
        if self.watch is None:return
        b,ctx,t0=self.watch
        age=self.t-t0
        p=e.p.animation
        lab=classify(ctx,p,age,e.p.character)
        if ctx=='near' and e.d.animation>=400 and age>=70:lab='lateGrab'
        if ctx=='guard' and age<12 and p>=80:return
        if lab is None and age<100:return
        j=COLS[ctx].index(lab) if lab in COLS[ctx] else None
        b.see(j);self.watch=None
        live.events.append(f'obs16:{ctx}:{lab if j is not None else "censored"}:{b.total}:{b.lam:.6f}')
    def take(self,live,e,ctx,stock,form):
        k=ctx+str(stock)
        rec=tables()['contexts'][k]
        if form not in rec['forms']:return
        key=(k,form)
        if key not in self.bands:self.bands[key]=Band(rec['forms'][form])
        b=self.bands[key]
        m,with_bayes,base,loss,pi=choose_band(b,ctx,stock,rec['actions'],self.rng.random())
        self.last=ctx+' '+m;self.net=b
        live.events.append(f'pick16:{ctx}:{m}:{with_bayes}:{base}:{loss:.6f}:{b.lam:.6f}')
        if self.watch is not None:
            self.watch[0].see(None);live.events.append('obs16:'+self.watch[1]+':censored:0:0')
        self.watch=(b,ctx,self.t)
        if ctx=='wave':self.observe(live,e)
        self.cool=self.t+24
        live.bot.pending=[]
        self.start(e,m,ctx)
    def start(self,e,m,ctx):
        self.clear();self.begin=self.t;self.move=m;self.ctx=ctx;self.s=face(e.p,e.d)
        self.delay=waiting(ctx,m);self.until=self.t+165
        self.seq=inputs(m,self.s)
        if m=='guard' and ctx in ('gap','guard'):self.seq=[orient(96,self.s)]*20
    def execute(self,live,e):
        m=self.move
        if not m:return
        _,d,p,g,dy,h,k=e.hist[-1]
        if self.t>self.until or d>=250 or 70<=d<80 or (h<e.hist[-2][-2] and d not in (30,36)):
            self.clear();return
        live.action='v16_'+m
        s=face(e.p,e.d)
        if self.delay:
            self.delay-=1
            if p>=250 or s!=self.s:
                self.clear();return
            return orient(96,s)
        if m=='storm':
            self.clear()
            if 1<=e.r[0x84e2]<=5 and g<=98:return live.combo('storm',e)
            return
        if m=='outer' and d==189:self.armed=True
        if m=='outer' and self.armed and d==0:
            lag=tables()['wake'].get(profile(e.p.character,e.r[0x82d7]))
            self.clear()
            if lag is None or p not in (316,312,331):return
            self.start(e,'quake','follow')
            self.seq=[0]*lag+self.seq
            live.events.append(f'outer16:{lag}')
            return self.seq.pop(0)
        if m=='head_stump' and self.ctx=='wallair':
            # Launch confirmed. Input while airborne so the grab resolves on touchdown.
            if d==209 and k<e.hist[-2][-1]:self.armed=True
            elapsed=self.t-self.begin
            if self.armed and elapsed==landing(profile(e.p.character,e.r[0x82d7])) and p in (286,288,293,309,313,328):
                self.start(e,'stump','follow')
                live.events.append('link16:landing_stump')
                return self.seq.pop(0)
            if self.armed and elapsed<landing(profile(e.p.character,e.r[0x82d7])):return 0
            if elapsed>=landing(profile(e.p.character,e.r[0x82d7])):self.clear();return
        elif m.startswith('head_') and d==209 and k<e.hist[-2][-1] and dy<0:
            tail={'head_roll':'ukemi','head_stump':'stump','head_cloud':'cloud'}[m]
            if tail=='stump' and p not in (307,312,316,331):
                self.clear();return  # Aerial raw stump never caught this launch.
            self.start(e,tail,'follow')
            live.events.append('link16:'+tail)
        if m=='quake_stump' and d==128 and k<e.hist[-2][-1]:self.stamp=self.t;self.armed=True
        if m=='quake_stump' and self.armed and self.t-self.stamp==33:
            if d==128 and p==307 and g<=46 and min(e.p.x,768-e.p.x)<=64:
                self.start(e,'stump','follow');live.events.append('link16:stump')
            else:self.clear();return
        if m.startswith('6A'):
            if d==133:self.armed=True
            if not self.seq:
                if self.armed and g<=70 and p<250 and abs(dy)<=3:
                    self.start(e,m[3:],'follow');live.events.append('link16:'+m[3:])
                else:self.clear();return
        if self.seq:return self.seq.pop(0)
        if m=='outer' and d in (192,189) or m=='quake_stump' and d==128 or m.startswith('head_') and d==209:return 0
        self.clear()
    def step(self,live,e):
        self.t+=1
        _,d,p,g,y,h,k=e.hist[-1]
        old=e.hist[-2];s=face(e.p,e.d)
        self.observe(live,e)
        prev,self.reserve=self.reserve,e.r[0x8446]
        blocked=d in (30,36) and prev is not None and self.reserve<prev<=103
        if not 0<min(h,k)<=max(h,k)<=103:
            self.clear();return
        if self.move:
            key=self.execute(live,e)
            if key is not None:return key
        b=live.bot
        if (live.string or live.route or live.head_chain or live.close_chain or live.jump_jab or
            live.super_keys or live.stock.ex or live.mid.exchange or live.wall.exchange or
            live.clark and live.clark.exchange or live.far or live.queue or live.wait or live.gc_wait or
            b.lock or b.age is not None or live.reply.active or live.cover or getattr(live,'wave',None)
            or getattr(live,'wave_brake',None) or getattr(live,'clark_jd',None) and live.clark_jd.tick is not None):return
        ch=e.p.character;ex=e.r[0x82d7];form=profile(ch,ex)
        stock=int(1<=e.r[0x84e2]<=5)
        ctx=None
        if b.pending and (b.action=='tenchi' or live.action.startswith(('boss_','ppo_','early_d','tenchi'))):return
        if blocked and g<=80 and min(e.d.x,768-e.d.x)<=64 and stock:ctx='guard'
        elif blocked and not ex and (ch,p) in ((27,141),(0,156)):ctx='gap'
        elif self.t<self.cool or live.wake:return
        elif blocked and p in (98,99,107,108) and d==36 and g<=46 and not b.pending:ctx='guard'
        elif d in (0,1,2,29,45,46,47):
            if not ex and p in FLIGHT.get(ch,{}) and p!=old[2] and g<=62 and abs(y)<=3:ctx='wave'
            elif (p in (7,17,18) and g<e.hist[-3][3] and min(e.p.x,768-e.p.x)<=64
                  and 65<=g<=90 and d in (0,2,29) and not b.pending):ctx='wallair'
            elif ((p in (7,17,18,117,123) and g<e.hist[-3][3] and 82<=g<=102 and d in (0,2,29) and p not in (18,))
                  and min(e.p.x,768-e.p.x)>64 and not any(e.hist[-j][0]&48 for j in range(1,7))):ctx='air'
            elif (p==108 and e.hist[-12][2]==108 and e.hist[-13][2]!=108 and 90<=g<=119
                  and abs(y)<=3 and h==e.hist[-13][-2]):ctx='whiff'
            elif abs(y)<=3 and 25<=g<=48 and p in (0,1,2,21,22,23,29,35,46):
                if min(e.p.x,768-e.p.x)<=64 and not b.pending:ctx='wall'
                elif (g<=44 and d not in (46,47) and not b.pending and
                      (p==46 and g<old[3] or p in (21,22,23) and old[2]==p)):ctx='near'
        if ctx:
            self.take(live,e,ctx,stock,form)
            return self.execute(live,e)

