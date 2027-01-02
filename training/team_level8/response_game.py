"""Shared neutral subgame. Only public motion, spacing, hit status and meter are inputs.
Rows are physical options. Their probabilities and gate come from paired offline trials.
"""
from collections import deque
import json
import numpy as np
from lab import signed, word, mask, flip
from options import Option, motion
from strategy import blend, GAMMA
from after_guard import impact

ACTIVE={0,1,2,21,22,23,24,28,29,30,31,34,35,36,37,45,46,47}
FORWARD={1,45,46,47}
COLS=('rush','strike','air','wait')
LABEL={'guard':'蹲防','high':'站防','roll':'前 AB','poke':'下 A','check':'站 D','upper':'下 C',
       'catch':'近 C','rising':'鬼燒','hop':'小跳 D','throw':'天地返','head':'頭上揮擊',
       'formation':'站 D 接三籟','seal':'下 C 接零技','kick_clone':'站 D 接祝詞','low_dp':'下段確認'}
PADS={'guard':[96]*14,'high':[64]*14,'roll':[mask('6AB')]*3,'poke':[33]*4,'check':[512]*4,
      'upper':[34]*4,'catch':[130]*4,'rising':motion('623C'),'hop':[16]*2+[0]*8+[512]*3,
      'throw':motion('632146C'),'head':[162]*4}
def actions(who,stock):
    common=['guard','high','roll','check','upper','catch','hop']
    return common+({27:['rising'],2:['head','throw'],15:['kick_clone','low_dp']+(['formation','seal'] if stock else [])}[who])

def intent(y):
    if y in FORWARD:return 'rush'
    if 3<=y<=19 or y in (84,85,93,94,102,103,111,112,117,120,121,122,123,124):return 'air'
    if 80<=y<250:return 'strike'
    if y in ACTIVE:return 'wait'
    return None

class Sensor:
    def __init__(self):
        self.prev=None
        self.age=0
        self.trail=deque(maxlen=8)
        self.meter=None
        self.spent=False
    def read(self,m):
        r,a,b=m.r,m.me,m.them
        h,q,x,y,g,c,s,z,flag=m.sample()
        meter=r[b+0x1e2]
        if self.prev!=y:self.spent=False
        if self.meter is not None and meter<self.meter:self.spent=True
        self.meter=meter
        self.age=self.age+1 if self.prev==y else 1
        self.prev=y
        dist=self.trail[-1][0] if self.trail else g
        self.trail.append((g,signed(r,b+24)))
        if (x not in ACTIVE or c or flag or min(h,q)<=0 or g>138
            or 0<z<128 or 0<r[b+0x125]<128 or r[b+0xe2]&96
            or abs(signed(r,a+38)-signed(r,b+38))>3):return
        w=r[a+112]
        zone=None
        if 39<=g<=78 and g<dist and y in FORWARD and x in FORWARD:
            zone='meet'
        elif x in FORWARD and g<dist and 68<=g<=138 and (y in (21,22,23) or 80<=y<128):
            zone='approach'
        elif (128<=y<245 and self.age>=38 and g<=96 and len(self.trail)==8
              and max(p[1] for p in self.trail)-min(p[1] for p in self.trail)<=2):
            zone='commit'
        if zone:return f'{w}/{zone}/{int(w==15 and s>0)}'

class Move:
    def __init__(self,m,name):
        self.name=name
        self.h,self.q,_,self.act=m.sample()[:4]
        self.face=m.face()
        self.tick=0
        self.option=None
    def next(self,m):
        h,q,x,y,d,c,s,z,flag=m.sample()
        if not min(h,q) or h<self.h or flag or self.face!=m.face() or impact(m.r,m.me):return
        i=self.tick
        self.tick+=1
        if self.name in PADS:
            if i>=len(PADS[self.name]):return
            k=PADS[self.name][i]
            return k if self.face else flip(k)
        if not self.option:
            # Don't commit to a long walk once a windup ends. Confirm at contact range.
            if d>37:
                if i>=24 or y!=self.act or x not in ACTIVE:return
                return 128 if self.face else 64
            if self.name in ('formation','seal') and not s:return
            self.option=Option(m,self.name)
        return self.option.next(m)

class Policy:
    def __init__(self,source,log):
        config=json.loads(source.read_bytes())
        self.version=config.get('version',1)
        self.tables=config['tables']
        for t in self.tables.values():
            t['p']=np.asarray(t['p'])
            t['M']=np.asarray(t['M'])
            assert t['columns']==list(COLS) and t['M'].shape==(len(t['actions']),len(COLS))
            assert np.min(t['p'])>=0 and abs(t['p'].sum()-1)<1e-7
            assert max(t['M']@t['q'])-min(t['p']@t['M'])<1e-6
        self.log=log
    def enter(self,n):
        self.round=n
        self.sensor=Sensor()
        self.move=self.observe=None
        self.cool=0
        self.counts={}
        self.rng=np.random.default_rng(42377+n)
        self.trust={}
        self.check=None
        self.selector=np.random.default_rng(97721+n)
    def record(self,f,kind,**extra):
        print(json.dumps(dict(round=self.round,f=f,event=kind,**extra)),file=self.log)
    def next(self,m,f,locked=False,busy=False):
        ctx=self.sensor.read(m)
        y=self.sensor.prev
        if self.check:
            key,start,h,q=self.check
            a,b=m.sample()[:2]
            if a<h or b<q or f-start>=60:
                # A separate discounted beta posterior measures whether we
                # actually won first contact. Whiff/no gain is not a success.
                success=int(q-b>h-a)
                wins,losses=self.trust[key]*GAMMA
                self.trust[key]=np.array([wins+success,losses+1-success])
                self.check=None
                self.record(f,'contact',key=key,success=success,delta=q-b-h+a)
        if ctx and self.version>=2:
            if '/commit/' in ctx and self.sensor.spent:ctx+='/meter'
            if '/approach/' in ctx and y<80:ctx+='/crouch'
        if self.observe:
            k,start,old=self.observe
            # Count at most one subsequent observed action. A hit or a continuing
            # animation is not evidence of a deliberate new action.
            if f-start>24 or y>=250 or m.r[m.them+0xe2]&96:
                self.observe=None
            elif y!=old and intent(y) and (self.version<2 or intent(y)!='wait' or f-start>=8):
                counts=self.counts[k]
                counts*=GAMMA
                counts[COLS.index(intent(y))]+=1.
                self.record(f,'observed',key=k,reply=intent(y),counts=counts.tolist())
                self.observe=None
        if locked:
            self.move=None
            return
        if self.move:
            pad=self.move.next(m)
            if pad is not None:return pad
            self.move=None
        if not ctx or f<self.cool or busy:return
        t=self.tables.get(ctx)
        if not t or not t['enabled']:return
        self.cool=f+36
        counts=self.counts.setdefault(ctx,np.zeros(len(COLS)))
        if self.version>=2:
            # Do not turn a pure equilibrium in a limited game into a
            # perpetual command. Retain the full underlying player as an
            # outside option. Prior has two units of effective evidence.
            wins,losses=self.trust.setdefault(ctx,np.zeros(2))
            prior=t['lift']/(t['lift']+t['discount'])
            trust=float((2*prior+wins)/(2+wins+losses))
            gate=float(self.selector.random())
            self.record(f,'gate',key=ctx,prior=prior,prob=trust,u=gate,adopt=gate<trust)
            if gate>=trust:return
            self.check=ctx,f,*m.sample()[:2]
        p,mix,info=blend(t,counts,np.ones(len(t['p']),bool))
        u=float(self.rng.random())
        def draw(probs):
            return min(len(probs)-1, int(np.searchsorted(np.cumsum(probs)/probs.sum(),u,side='right')))
        i=draw(mix)
        name=t['actions'][i]
        self.label='賽局 / '+LABEL[name]
        self.move=Move(m,name)
        self.observe=ctx,f,y
        self.record(f,'choice',key=ctx,act=y,gap=m.gap(),age=self.sensor.age,name=name,
                    policy=mix.tolist(),nash=p.tolist(),u=u,changed=bool(i!=draw(p)),**info)
        return self.move.next(m)
