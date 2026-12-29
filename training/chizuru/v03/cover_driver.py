"""v0.3+G. Ordinary play is ReachDriver. Only an actual block arms the new game."""
import json
import numpy as np
from reach_c import ReachDriver
from strategy import ROOT, GAMMA, digest, word, guard, blend
from cover import contact, Cover, zone, ROWS, COLS, DURATION

CONFIG=ROOT/'v03/cover_tables.json'


def attach_cover(book,config=CONFIG):
    c=json.loads(config.read_bytes())
    assert c['model']==digest(book.folder/'model/chizuru_ppo.pt')
    assert c['horizon']==DURATION and all(digest(config.with_name(k))==v for k,v in c['inputs'].items())
    book.cover_counts={}
    book.cover_tables=c['tables']
    for t in book.cover_tables.values():
        assert tuple(t['actions'])==ROWS and tuple(t['columns'])==COLS
        for k in ('p','q','M'):
            t[k]=np.asarray(t[k])
            assert np.all(np.isfinite(t[k]))
        assert (t['M'].shape==(len(ROWS),len(COLS)) and t['p'].min()>=0 and t['q'].min()>=0
                and abs(sum(t['p'])-1)<1e-6 and abs(sum(t['q'])-1)<1e-6
                and max(t['M']@t['q'])-min(t['p']@t['M'])<1e-6)


class GuardDriver(ReachDriver):
    def __init__(self,m,book):
        super().__init__(m,book)
        self.cover_due=''
        self.cover=None
        self.previous_block=False
        self.last_hit=-1000
        self.cover_count=0
        self.wait_joe=False
        self.accepted=False
        self.cover_log=[]
        self.counts=book.cover_counts.setdefault(int(m.r[m.them+112]),np.zeros(len(COLS)))

    def arm(self,context):
        self.cover_due=context
        self.cover=None
        self.current=None
        self.follow.clear()
        self.chain.clear()
        self.started=self.landed=self.seal_hit=None
        self.seal_hits.clear()
        self.chip=self.forced=None
        self.memory.pending=None
        self.ctx=self.ten_game=self.ten_label=''
        self.c_starter=''
        self.wake=0

    def pick_cover(self,rng):
        ctx=self.cover_due
        t=self.book.cover_tables[ctx]
        p,mix,info=blend(t,self.counts,np.ones(len(ROWS),bool))
        u=float(rng.random())
        c=np.cumsum(mix)
        i=int(np.searchsorted(c/c[-1],u,side='right'))
        self.cover_due=''
        self.ctx=ctx
        self.accepted=False
        self.cover=Cover(ROWS[i])
        self.last_choice=self.frames
        self.name=ROWS[i]
        self.events.append(self.name)
        self.last_game=dict(table=ctx,**info,nash=p.tolist(),policy=mix.tolist(),
                            trigger=self.trigger,columns=COLS,rows=ROWS)
        top=tuple((ROWS[j],round(100*float(mix[j]),1)) for j in mix.argsort()[::-1][:3] if mix[j]>0)
        record=dict(source='cover',action=self.name,u=u,prob=float(mix[i]),game=self.last_game)
        return self.cover.next(self.m),top,record

    def poll(self):
        self.wait_joe=False
        if self.cover_due:
            return None
        if self.cover is not None:
            key=self.cover.next(self.m)
            if key is not None:
                return key
            self.cover=None
            self.ctx=''
        # Don't throw a fresh reflector into Joe's retreat after a lost exchange.
        # Return control as soon as the recovery/roll ends. Use only visible ACT and range.
        m=self.m
        pad=super().poll()
        if (pad is None and not self.wake and self.forced is None and not self.ten_game and
                m.r[m.them+112]==5 and self.frames-self.last_hit<=180 and m.gap()>=125
                and word(m.r,m.them+114) in (48,49,50,51,52,53,168,169,170)):
            self.wait_joe=True
            pad=guard(m)
            self.name='block_high' if pad in (64,128) else 'block_low'
            self.ctx=''
        return pad

    def tick(self,key):
        m=self.m
        prev=m.sample()[0]
        done=super().tick(key)
        if m.sample()[0]<prev:
            self.last_hit=self.frames
        impact=not done and contact(m)
        if impact and not self.previous_block:
            self.trigger=dict(f=self.frames,act=word(m.r,m.me+114),gap=m.gap())
            self.arm(zone(m.gap()))
            self.events.append('blocked_close_game')
        elif self.cover and not self.accepted:
            self.cover.read(m)
            reply=self.cover.response
            if reply:
                self.counts*=GAMMA
                self.counts[COLS.index(reply)]+=1
                self.accepted=True
                self.cover_count+=1
                self.memory.updates+=1
                self.cover_log.append(dict(f=self.frames,decision=self.last_choice+1,ctx=self.ctx,
                    response=reply,act=word(m.r,m.them+114),counts=self.counts.tolist()))
        self.previous_block=impact
        return done
