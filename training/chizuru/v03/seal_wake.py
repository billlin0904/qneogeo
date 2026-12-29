"""Confirm 2B, 2A, 2141236A, then classify the opponent's actual landing."""
import json
import numpy as np

from strategy import ROOT, INDEX, edge, orient
from lab import digest, hp
from tenzui import TenzuiDriver, attach

CONFIG = ROOT/'v03/seal_tables.json'
LOW_SEALS = ('low_seal','wake_low_seal')
PREFIX = ((97,1),(88,2),(178,3))


def enable(book, config=CONFIG):
    attach(book)
    cfg = json.loads(config.read_bytes())
    assert cfg['model']==digest(book.folder/'model/chizuru_ppo.pt')
    book.seal_clock = cfg['clock']
    for key,t in cfg['tables'].items():
        assert key.startswith('seal-')
        t['ix'] = np.array([INDEX[n] for n in t['actions']])
        for k in ('M','p','q'):
            t[k] = np.asarray(t[k])
        assert abs(t['p'].sum()-1)<1e-6 and max(t['M']@t['q'])-min(t['p']@t['M'])<1e-6
        book.tables[key] = t


def adjust(option, wall):
    """Only adjust a fresh plan for a normal knockdown from the seal."""
    n,w,p = option.name,option.w,option.pad
    if not wall and n in ('wake_low','wake_low_seal','wake_late6C','wake_late6D','wake_tick6C'):
        assert w>=34
        # 3F forward + 2F release registers a run even when exiting ACT 180.
        # Brake before 2B so down is held at the light-kick input.
        p[:25] = [128]*3+[0]*2+[128]*19+[32]
    if n=='wake_low':
        # A held direction at the end of the input buffer keeps 2A from
        # becoming a standing A after the preceding low kick.
        p[w+14:w+17]=[32]*3
    return option


class SealDriver(TenzuiDriver):
    def __init__(self,m,book):
        super().__init__(m,book)
        self.seal_hits = []
        self.seal_hit = None

    def choose(self,i):
        self.seal_hits.clear()
        self.seal_hit = None
        ctx = self.ten_game
        pad = super().choose(i)
        if ctx.startswith('seal-'):
            adjust(self.current,int(ctx.split('-')[1]))
            assert pad==orient(self.m,self.current.pad[0])
        return pad

    def tick(self,key):
        m = self.m
        if self.name not in LOW_SEALS:
            return super().tick(key)
        prev,foe = hp(m.r,m.me),hp(m.r,m.them)
        done = super().tick(key)
        h,p,x,y,gap,q,*_ = m.sample()
        if done or h<prev or m.r[m.them+112]>=38:
            self.seal_hit = None
            self.seal_hits.clear()
        elif p<foe:
            self.seal_hits.append((x,q))
            if tuple(self.seal_hits)==PREFIX:
                self.seal_hit = self.frames,m.face()
                self.events.append('confirmed_low_seal')
        if self.seal_hit and y==69:
            self.seal_hit = None
            self.events.append('seal_tech')
        return done

    def poll(self):
        pad = super().poll()
        if not self.seal_hit:
            return pad
        stamp,side = self.seal_hit
        age = self.frames-stamp
        if pad is not None and age<=80:
            return pad
        self.seal_hit = None
        if pad is not None or self.forced is not None or self.m.face()!=side:
            return pad
        m = self.m
        _,_,x,y,gap,_,stock,*_ = m.sample()
        wall = int(edge(m)<=5)
        key = f'{m.r[m.them+112]}:{m.side}:{wall}'
        c = getattr(self.book,'seal_clock',{}).get(key)
        if c and (age,x,y)==(c[1],c[3],c[4]) and abs(c[2]-gap)<=6:
            self.wake = c[0]
            self.ten_game = f'seal-{wall}-{int(stock>0)}'
            self.events.append('seal_wake')
        return pad
