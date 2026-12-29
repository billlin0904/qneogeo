"""Team P1 Iori. Causal reactions before commitment, plus ordinary throw tech.

Only current fighter observations, recently applied inputs and visible attack
phases are used. The replay indices live exclusively in the offline harness.
"""
from collections import deque

RYO, CLARK, ATHENA, TERRY = 6, 11, 12, 3
ROBERT, JOE, MARY = 7, 5, 25
TECH = {(RYO, 211), (RYO, 212), (TERRY, 198), (TERRY, 199), (ROBERT,224)}
GROUND = {0, 1, 2, 21, 22, 23, 24, 25, 26, 27, 29, 30, 31, 32, 33, 34, 35, 36, 37}
LAND = {9, 18}
LEFT, RIGHT, UP, DOWN, A, B, C, D = 64, 128, 16, 32, 1, 256, 2, 512
LABELS = dict(tech='普通投拆投', roll='抓前滾收招', warp='截瞬移', empty='截空跳落地',
              hop='後跳避突進投', release='避落地搶投', retreat='避防後搶投',
              high='跳入站防', low='下段續防', wait='暫緩闇拂', rush='閃突進',
              intercept='遠 D 截突進投', grab='近身搶投', chain='落地續守',
              stop='攔前衝搶投', special='突進技站防', slide='滑行續蹲防',
              cutoff='截雙向接近', air_throw='下 C 截空抓', clear='閃貼身搶投',
              brake='防後下 B 煞車', rising='前 C 截起跳抓', space='站 D 攔前走')

def word(r, pos):
    return r[pos] + 256*r[pos+1]

def coord(r,pos):
    return (word(r,pos)^32768)-32768

class IoriDefense:
    def __init__(self):
        self.inputs=deque(maxlen=8)
        self.last=None
        self.pending=deque()
        self.tag=''
        self.cool=0
        self.lock=0
        self.clark=0
        self.started=None

    def next(self, r, raw, override=None):
        a,b=0x8100,0x8300
        x,y=word(r,a+114),word(r,b+114)
        foe=r[b+112]
        dx=coord(r,b+24)-coord(r,a+24)
        d=abs(dx)
        h=coord(r,a+38)-coord(r,b+38)
        forward,back=(RIGHT,LEFT) if dx>=0 else (LEFT,RIGHT)
        self.started=None
        last=self.last
        self.last=(x,y,d)
        self.cool=max(0,self.cool-1)
        self.lock=max(0,self.lock-1)
        self.clark=max(0,self.clark-1)

        def finish(pad):
            self.inputs.append(pad)
            return pad,self.tag if pad is not None and self.tag else ''
        def take(name,pad,extra=(),cool=0):
            self.started=dict(rule=name,x=x,y=y,foe=foe,gap=d,height=h,raw=raw)
            self.tag=name
            self.pending=deque(extra)
            self.cool=cool
            return finish(pad)
        def close_c(name):
            # Hold through the end of the facing correction. A short edge
            # disappears in the turn animation when they roll through us.
            return take(name,forward|C,[forward|C]*5,20)

        if override is not None or r[a+112]!=27 or max(r[a+312],r[b+312])>=128:
            self.pending.clear()
            self.tag=''
            return finish(override if override is not None else raw)

        # The original neutral guard is often varying between back and down-back.
        # Sustain the break chord through the actual break window, then release.
        if x in (424,425) and (foe,y) in TECH and (foe!=ROBERT or not r[b+471]):
            if self.tag!='tech':
                return take('tech',back|C)
            return finish(back|C)
        # A buffered 2B after blocking Joe's low jab cannot reach him
        # at this gap. Do not release guard into the follow-up.
        if (foe==JOE and not r[b+471] and x in (27,30,36) and y==89
                and r[a+226]&96==32 and d>=55 and raw==(DOWN|B)):
            return take('brake',back|DOWN)
        if x>=250 or r[a+226]&96 or any(0<r[p+293]<128 for p in (a,b)):
            self.pending.clear()
            self.tag=''
            return finish(raw)
        if self.tag=='intercept' and x in (114,115):
            # The standing D has started. Stop the input buffer immediately.
            self.pending.clear()
        if self.pending:
            return finish(self.pending.popleft())
        self.tag=''
        if foe not in (RYO,CLARK,ATHENA,TERRY,ROBERT,JOE,MARY) or x not in GROUND or r[a+471]:
            return finish(raw)

        if foe in (ROBERT,JOE,MARY) and not r[b+471]:
            closing=last is not None and d<last[2]
            if foe==MARY:
                # Her 147 travels above the floor before hitting low. Stop
                # the backdash at startup, not after we are airborne.
                if y in (145,146,147) and -4<=h<=18:
                    self.tag='slide'
                    return finish(back|DOWN)
                # 136 is the low arc of the aerial grab. Once we are
                # under its apex, there isn't time to start a far C.
                if (not self.cool and y==136 and last and last[1]!=136
                        and 110<=d<=150 and 1<=h<=12):
                    return take('rising',forward|C,[forward|C]*4,26)
                if not self.cool and y==137 and closing and 95<=d<=124 and 55<=h<=78:
                    return take('air_throw',DOWN|C,[DOWN|C]*4,24)
                if not self.cool and x==y==1 and closing and d<=46 and raw==(DOWN|B):
                    return take('clear',forward|A|B,[forward|A|B]*2,25)
            if not self.cool and abs(h)<=3:
                if foe==ROBERT:
                    if x==y==1 and closing and 140<=d<=150 and raw==0:
                        return take('space',D,[D]*4,22)
                    if y==46 and closing and d<=80 and x in (0,1,21,22,23):
                        return close_c('stop')
                    if x in (21,22,23,37) and y==0 and d<=40 and raw==(DOWN|B):
                        return close_c('grab')
                    if last and last[1]==52 and y==53 and d<=40:
                        return close_c('roll')
                    # Don't finish a double-tap into a walking throw.
                    if x in (0,1) and y==1 and closing and d<=68 and raw==forward:
                        return close_c('cutoff')
                    if x==35 and y==159 and last and last[1]!=159 and d<=35:
                        return close_c('grab')
                if foe==JOE:
                    if last and y==53 and last[1]==52 and d<=42:
                        return close_c('roll')
                    if x==y==1 and closing and d<=60:
                        return close_c('cutoff')
                    if x in (21,22,23) and y==1 and closing and d<=52:
                        return take('cutoff',C,[C]*4,18)
                    if x in (36,37) and y==0 and d<=35 and raw==(DOWN|B):
                        return close_c('grab')
        if foe==CLARK:
            if y in (161,162):
                self.clark=11
            if y==161 and 100<=d<=155 and not self.cool:
                return take('intercept',D,[D]*2,18)
            if y in (162,164) and self.clark and d<=68 and not self.cool:
                return take('hop',back|UP,[back|UP]*4+[back]*2+[D]*2,20)
            if not self.cool and d<=53 and x==37 and y in (0,10) and last and last[0]==36:
                return take('release',UP,[UP]*5+[0,D,D],20)
            if not self.cool and d<=64 and last and last[0]==97 and y in (34,36):
                return take('retreat',back|UP,[back|UP]*5,20)

        if foe in (RYO,ATHENA) and not self.cool and last:
            if y==53 and last[1]==52 and d<=42:
                return close_c('roll')
            if foe==ATHENA and d<=42:
                if y==158 and d>=24:
                    return close_c('warp')
                if y==10 and last[1] in LAND and h==0:
                    return close_c('empty')
                if y==0 and d<=36 and raw==(DOWN|B) and x in (0,1,21,23):
                    return close_c('grab')
        # Avoid repeating a passive throw-break loop. Act before they get
        # in range, only on an observed dash or mutual forward movement.
        if last and not self.cool and abs(h)<=3 and d<last[2]:
            if (foe==RYO and y==45 and d<=65) or (foe==TERRY and x==y==1 and d<=52):
                return close_c('stop')
        if ((foe==RYO and y==208 and d<=100) or
                (foe==TERRY and y in (128,129,130,131) and d<=195)):
            if not self.lock:
                self.lock=10
                return take('special',back)
            self.tag='special'
            return finish(back)
        if foe==RYO and y==131 and d<=83 and not self.cool:
            return take('rush',forward|A|B,[forward|A|B],25)
        if foe==TERRY:
            if last and last[0]>=250 and last[1]==10 and d<=48 and y==0:
                return take('chain',back|DOWN,[back|DOWN]*7)
            # Don't stand on the cancel from the low jab to the sweep.
            if (y in (88,97,115) and d<=108 and abs(h)<=4 or
                    y==46 and d<=175 and d>55):
                if not self.lock:
                    self.lock=12
                    return take('low',back|DOWN)
                self.tag='low'
                return finish(back|DOWN)
            if y in (112,122,123) and h>1 and d<=115:
                if not self.lock:
                    self.lock=12
                    return take('high',back)
                self.tag='high'
                return finish(back)

        # Catch the forward+A edge before the projectile becomes irreversible.
        # Do not cancel an active combo, a projectile already cast, or an input
        # at point-blank range. Watch the stance during the brief recovery.
        if ((foe in (TERRY,RYO) and d>=145 or foe==ROBERT and not r[b+471] and 145<=d<=215)
            and y in (0,1,2,7,8,9,17,18,45,46)
            and raw & A and raw & forward and not raw & (B|C|D)
            and any(k & DOWN for k in self.inputs)):
            if not self.lock:
                self.lock=12
                return take('wait',back)
            self.tag='wait'
            return finish(back)
        if foe==RYO and y in (168,169) and d>=65:
            self.tag='wait'
            return finish(back)
        return finish(raw)
