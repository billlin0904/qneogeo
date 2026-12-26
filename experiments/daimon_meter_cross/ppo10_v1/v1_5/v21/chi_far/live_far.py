"""Chizuru-only extension. No access to the opponent input, traces or future frames."""
from pathlib import Path
import sys,hashlib,json,random
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'show'))
from counter21 import Live as Short
from live21 import release,face
from timing import ARMS,COLS,WINDOW,Route,eligible
from base12 import Band
from options20 import observed

@lru_cache(None)
def tables_far():
    data=json.loads((ROOT/'game.json').read_bytes())
    assert tuple(data['rows'])==ARMS and tuple(data['cols'])==COLS
    assert data['timing']==hashlib.sha256((ROOT/'timing.py').read_bytes()).hexdigest()
    return {int(k):v for k,v in data['tables'].items()}

class Readout:
    """Learn the visible follow-up per animation, even when spacing precluded a punish."""
    def __init__(self):
        self.bands={p:Band(rec) for p,rec in tables_far().items()}
        self.act=self.pending=self.last=None
        self.age=self.quiet=self.count=0
        self.first=0
        self.display=0
    def observe(self,p,g,events):
        self.display=max(0,self.display-1)
        if self.pending:
            src=self.pending
            # Do not turn a hit, a throw, or an automatic second phase into a choice.
            if p>=250 or 70<=p<80:
                self.bands[src].see(None)
                self.pending=None
                events.append(f'farx:censor:{src}')
            elif self.quiet or not (p==src or src==170 and p==171):
                self.quiet+=1
                col=observed(p,15,0)
                if col is None and self.quiet>=15:col=3
                if col is not None:
                    b=self.bands[src]
                    b.see(col)
                    self.count+=1
                    self.pending=None
                    events.append(f'farx:obs:{src}:{COLS[col]}:{b.total}:{b.lam:.7f}')
        if p!=self.last:
            self.last=p;self.first=g;self.age=0
            if p in WINDOW:
                self.pending=p;self.quiet=0
        else:self.age+=1

class Live(Short):
    def install20(self,seed):
        super().install20(seed)
        self.fx=Readout()
        self.rng_fx=random.Random(seed+21515)
        self.chain_fx=None

    def busy_fx(self):
        return (self.chi_keys or self.string or self.route or self.head_chain or self.close_chain
                or self.super_keys or self.stock.ex or self.mid.exchange or self.wall.exchange
                or self.bot.lock or self.jump_jab or self.gc_wait or self.reply.active
                or (self.r20 and self.r20.sent) or getattr(self,'wave',None)
                or getattr(self,'wave_jump',False) or getattr(self,'wave_brake',None))

    def pad(self,e,decide):
        if e.d.character!=2 or e.p.character!=15 or e.r[0x82d7]!=0:
            self.chain_fx=None
            return super().pad(e,decide)
        _,d,p,g,dy,_,_=e.hist[-1]
        from aes_hp import read_life
        # Arena already normalizes Daimon to the second block. read_life returns P2 first.
        h,k=read_life(e.r)
        s=face(e.p,e.d)
        obs=self.fx
        obs.observe(p,g,self.events)
        if (self.chain_fx is None and min(h,k)>0 and abs(dy)<=3 and
                eligible(p,obs.age,obs.first,g,d,e.r[0x83e2],e.r[0x8425]) and not self.busy_fx()):
            band=obs.bands[p]
            arm=self.rng_fx.choices(ARMS,weights=band.pi,k=1)[0]
            self.events.append(f'farx:pick:{p}:{arm}:{obs.first}:{g}:{band.total}:{band.lam:.7f}:{band.loss:.7f}')
            obs.act=p;obs.display=183
            release(self);self.queue.clear()
            self.r20=None;self.reply.shield=0;self.reply.age=None
            self.chain_fx=Route(arm,p,s,h,k)
        if self.chain_fx is not None:
            r=self.chain_fx
            x=r.step(d,p,s,h,k)
            self.events.extend('farx:'+tag for tag in r.ev)
            r.ev.clear()
            if x is not None:
                self.learn20(p,15,0)
                self.no_grab20=max(0,self.no_grab20-1)
                self.chi_guard.observe(d,p,g,e.r[0x8425],e.r[0x83e2]&96)
                self.action='fx_'+r.phase
                return x
            self.events.append('farx:release')
            self.chain_fx=None
        return super().pad(e,decide)

def fields(bot):
    fx=bot.fx
    b=fx.bands.get(fx.act)
    return [fx.count,fx.act or 0,b.total if b else 0,b.lam if b else 0,
            *([round(float(v),8) for v in b.q] if b else [0]*4),
            *([round(float(v),8) for v in b.pi] if b else [0]*4)]
