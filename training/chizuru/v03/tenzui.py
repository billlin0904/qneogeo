"""v0.3+C execution layer: hit-confirm 214D and time its own knockdown."""
from collections import deque
import json
import numpy as np

from punish import PunishDriver, motion
from strategy import ROOT, INDEX, NAMES, MIX, edge, orient, word, digest

CONFIG = ROOT / 'v03' / 'tenzui_tables.json'
FOLLOW = (0, 0, 0, *motion('214D'))
STARTERS = {'poke':98, 'mid_clone':106, 'kick_clone':107}


def attach(book, path=CONFIG):
    cfg = json.loads(path.read_bytes())
    assert cfg['model']==digest(book.folder/'model/chizuru_ppo.pt')
    book.ten_clock = cfg['clock']
    for key, table in cfg['tables'].items():
        assert key.startswith('ten-')
        table['ix'] = np.array([INDEX[n] for n in table['actions']])
        for k in ('M', 'p', 'q'):
            table[k] = np.asarray(table[k])
        assert abs(table['p'].sum()-1)<1e-6
        assert max(table['M'] @ table['q']) - min(table['p'] @ table['M']) < 1e-6
        book.tables[key] = table


class TenzuiDriver(PunishDriver):
    def __init__(self, m, book):
        super().__init__(m, book)
        self.follow = deque()
        self.chain = []
        self.started = self.landed = None
        self.ten_game = ''
        self.ten_label = ''

    def choose(self, i):
        self.chain.clear()
        self.follow.clear()
        self.started = self.landed = None
        self.ten_label = self.ten_game = ''
        return super().choose(i)

    def tick(self, key):
        m = self.m
        old, life = m.sample()[:2]
        done = super().tick(key)
        h, p, x, y, gap, combo, *_ = m.sample()
        if done or h < old or m.r[m.them+112] >= 38 or self.name not in STARTERS:
            self.follow.clear()
            self.chain.clear()
            self.started = self.landed = None
            return done
        if p < life:
            self.chain.append((x,combo))
            required = [(STARTERS[self.name],1),(212,2),(142,3)]
            if self.chain == required and self.frames-self.last_choice <= 80:
                self.started = self.frames
                self.follow_face = m.face()
                self.follow.extend(FOLLOW)
                self.events.append('confirmed_142')
            elif self.chain == required+[(158,4)] and self.started is not None:
                self.landed = self.frames
                self.events.append('confirmed_158')
        return done

    def poll(self):
        m = self.m
        self.forced = None
        if self.follow:
            if (word(m.r,m.me+114)==142 and m.face()==self.follow_face
                    and word(m.r,m.them+114) != 69):
                self.ten_label = '祝詞 → 天瑞'
                return orient(m, self.follow.popleft())
            self.follow.clear()
            self.started = None
        key = super().poll()
        if self.landed is not None and (key is None or self.frames-self.landed>60):
            age = self.frames-self.landed
            self.landed = None
            if key is None and self.forced is None:
                self.arm_wake(age)
        return key

    def arm_wake(self, age):
        m = self.m
        wall = int(edge(m)<=5)
        tag = f'{m.r[m.them+112]}:{m.side}:{wall}'
        clock = getattr(self.book,'ten_clock',{}).get(tag)
        if not clock or m.face()!=self.follow_face:
            return
        _,_,x,y,gap,_,stock,*_ = m.sample()
        w, delay, expected_gap, mine, theirs = clock
        if (x,y,age) != (mine,theirs,delay) or abs(gap-expected_gap)>5:
            return
        self.wake = w
        self.ten_game = f'ten-{wall}-{int(stock>0)}'
        self.events.append('tenzui_wake')

    def observe(self):
        if not self.ten_game:
            return super().observe()
        # Reuse the learned action logits, but the clock, allowed options,
        # payoff matrix and Bayesian observations are separate from 2D.
        self.ctx = self.ten_game
        t = self.book.tables[self.ctx]
        valid = np.ones(len(t['actions']),bool)
        p, mixed, info = self.memory.infer(self.ctx,t,valid)
        legal = np.zeros(len(NAMES),bool)
        prior = np.zeros(len(NAMES),np.float32)
        self.delta = prior.copy()
        legal[t['ix']] = True
        prior[t['ix']] = MIX*mixed
        self.delta[t['ix']] = MIX*(mixed-p)
        self.last_game = dict(table=self.ctx, clock=self.wake, **info)
        return np.stack(self.history),legal,prior
