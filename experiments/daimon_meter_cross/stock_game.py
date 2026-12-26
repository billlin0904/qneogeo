"""Close wake-up only. Each round freezes the stock table at the draw."""
from roll import command,face,orient
from arsenal import String
from quake_timing import TIMES
from wall_game import WallBelief
import numpy as np,json,random
from pathlib import Path
LABELS=('stand','low','jump','jab','forward','back','throw')
BASE=('throw','head','jab_tenchi','guard')
PLUS=BASE+('hell','jab_hell','close_hell','storm')
class Exchange:
    def __init__(self,arm):
        self.arm=arm;self.t=0;self.chain=None;self.keys=[]
    def step(self,e):
        self.t+=1
        _,d,p,g,y,h,k=e.hist[-1]
        t=self.t;dur=TIMES[e.p.character][0];s=face(e.p,e.d);a=self.arm
        if d>=250 or 70<=d<80 or d==155 or not 1<=min(h,k)<=max(h,k)<=103:return None
        at=max(1,dur-{'throw':5,'head':8,'jab_tenchi':8,'guard':0,'hell':13,'storm':13,'jab_hell':8,'close_hell':9}[a])
        if t<at:return 0
        if t==at:
            if a=='head':self.keys=[orient(162,s)]*7
            elif a in ('throw','hell'):self.keys=list(command('tenchi' if a=='throw' else a,'C',s))
            elif a!='guard':self.chain=String(a,s)
        if self.chain:
            x=self.chain.step(e)
            if x is not None:return x
            self.chain=None
        if self.keys:return self.keys.pop(0)
        if t>dur+26:return None
        return orient(64 if y<0 and p<125 else 96,s)

class Policy(WallBelief):
    def __init__(self,meter):
        data=json.loads(Path(__file__).with_suffix('.json').read_text())[meter]
        self.arms=PLUS if meter else BASE
        self.labels=LABELS
        assert list(self.arms)==data['arms'] and list(LABELS)==data['labels']
        self.M=np.array(data['matrix']);self.base=np.array(data['base'])
        assert abs(min(self.base@self.M)-max(self.M@data['opponent']))<1e-6
        self.c=np.zeros(len(LABELS));self.mass=self.total=0;self.last='none'
        self.update()

class Stock:
    def __init__(self,belief,seed):
        if not hasattr(belief,'stock_pair'):belief.stock_pair=(Policy(0),Policy(1))
        self.tables=belief.stock_pair;self.rng=random.Random(seed+611)
        self.ex=None;self.watch=0;self.b=self.tables[0];self.cool=0
    def step(self,l,e):
        _,d,p,g,y,h,k=e.hist[-1];m=int(1<=e.r[0x84e2]<=5)
        self.cool=max(0,self.cool-1)
        if self.watch:
            self.watch+=1;label=None
            if p in (3,4,7,8,11,12,15,17):label='jump'
            elif p in (51,52,53,54):label='forward' if g<self.lastgap else 'back'
            elif p in (80,81):label='jab'
            elif d>=400 and d<500:label='throw'
            elif p in (27,28,29,30,31,32):label='stand'
            elif p in (33,34,35,36,37,38):label='low'
            elif self.watch>48 or d>=250 or d in (155,156,169):label='other'
            if label:
                self.b.see(label);self.watch=0;l.events.append('stock_seen_'+label)
        self.lastgap=g
        if not self.ex and not self.watch:self.b=self.tables[m]
        if (not self.ex and not self.watch and p==72 and l.wake==1 and g<=86
                and d in (0,1,2,21,22,23,45,46,47) and e.p.character in TIMES
                and not (l.bot.lock or l.queue or l.route or l.string or l.head_chain or l.close_chain
                         or l.cover or l.wait or l.super_keys or l.mid.exchange or l.wall.exchange
                         or l.bot.age is not None or l.bot.pending and l.bot.action=='tenchi')):
            arm=self.rng.choices(self.b.arms,self.b.pi)[0]
            self.ex=Exchange(arm);self.watch=1;l.bot.pending=[]
            l.events.append('stock_pick_'+str(m)+'_'+arm)
        if self.ex:
            x=self.ex.step(e)
            if x is not None:
                l.action='stock_'+self.ex.arm;return x
            self.ex=None
    def upgrade(self,l,e,key):
        # Change only a new neutral throw, never a confirmed combo or quick anti-roll.
        _,d,p,g,y,h,k=e.hist[-1]
        if (self.cool or l.action!='tenchi' or len(l.bot.pending)!=15 or not 1<=e.r[0x84e2]<=5
            or l.bot.lock or abs(y)>4 or not 1<=min(h,k)<=max(h,k)<=103):return key
        arm=None
        if p in (46,52) and g<=80 and d in (0,1,2,21,22,23):arm='close_hell'
        elif d in (21,22,23) and p==0 and g<=54:arm='close_hell'
        elif d==46 and g<=74 and p in (0,1,2,106,149):arm='jab_hell'
        elif d in (0,1,2,46,47) and p in (0,1,2,79) and g<=78:arm='hell'
        if not arm:return key
        self.cool=48;l.bot.pending=[];l.pursuit=None
        if arm!='hell':return l.combo(arm,e)
        l.super_reason='meter_hell';l.super_face=face(e.p,e.d)
        l.super_keys=list(command('hell','C',l.super_face));l.events.append(l.super_reason)
        return l.super_step(e)
