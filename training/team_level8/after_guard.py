"""Causal P1 post-block arbitration for the three AES Team Play controllers.

Only look at the current RAM and the previous guard event. Keep the native
AI's decisions until there is a plausible, reachable recovery. A predicted
window is not recorded as a landed punish until the game confirms a hit.
"""
from lab import mask, flip, hp, word, signed
from punish import ConfirmC

GUARD_IMPACT = (0x1D130, 0x1D154)
GUARD_STUN = 0x1D1C0
IORI, DAIMON, CHIZURU = 27, 2, 15
FINISH = (25, 50, 75)

# The same ACT number means different things on different characters.
# (defender, attacker, move at contact, current phase) -> tested upper
# bounds for distance and relative height. No clock, seed or future inputs.
KYO, ANDY, RYO, YURI, RALF, YASHIRO, CHRIS, SHINGO = 0, 4, 6, 8, 10, 21, 23, 37
ROBERT, LEONA, CHIN = 7, 9, 14
RECOVERY = {
    # Far standing C can reach an extended hurtbox even at a large
    # centre-to-centre distance. Never use this as a blanket reach.
    (DAIMON, KYO, 116, 156): (132, 4),
    (DAIMON, RALF, 138, 140): (92, 6),
    (DAIMON, ROBERT, 129, 129): (116, 4),
    (DAIMON, LEONA, 203, 203): (124, 4),
    (DAIMON, LEONA, 154, 155): (64, 4),
    (IORI, RALF, 138, 140): (90, 6),
    (IORI, CHRIS, 147, 151): (64, 52),
    (IORI, YASHIRO, 150, 150): (86, 4),
    (IORI, SHINGO, 151, 153): (68, 4),
    (IORI, ANDY, 136, 136): (108, 4),
    (IORI, ANDY, 241, 241): (66, 16),
    (CHIZURU, YURI, 145, 147): (70, 4),
    (CHIZURU, YURI, 106, 144): (94, 38),
}

# A match with an intermediate phase takes priority over the original
# distance gate. Return control on a new impact, phase change or expiry.
# Never convert a general proximity guard into a punish.
CONTINUATIONS = {
    # opponent, impact ACT, current ACT -> reach, hold cap in ticks
    (CHRIS, 147, 149): (65, 10),
    (CHRIS, 186, 146): (70, 14),
    (YASHIRO, 147, 148): (55, 10),
    (YASHIRO, 148, 147): (55, 10),
    (ANDY, 151, 151): (84, 26),
    (ANDY, 187, 187): (70, 12),
    (ANDY, 187, 188): (70, 12),
}


def response(who, foe, origin, act, gap, height, dx, rc):
    if not 2 <= rc <= 4 or gap <= 0:
        return None, 0
    if who == IORI:
        chain = CONTINUATIONS.get((foe, origin, act))
        if chain and gap <= chain[0]:
            return 'low', chain[1]
        if (foe == RALF and origin == 148 and act == 149 or
                foe == RYO and origin == 132 and act == 134 and gap > 85 and height > 55):
            return None, 0
    # The standing kick -> far C transition is also possible in a live
    # string. Only intercept the long, grounded extensions we could punish.
    # A closer 103 -> 99 against Leona hit Daimon before his startup.
    if (who == DAIMON and foe in (CHIN, ANDY) and (origin, act) == (103, 99)
            and 100 <= gap <= 124 and abs(height) <= 3 and 0 <= dx <= 2):
        return 'C', 0
    limit = RECOVERY.get((who, foe, origin, act))
    if limit and gap <= limit[0] and -4 <= height <= limit[1] and dx <= 2:
        # Yuri can cancel a normal into a rising approach. Only attempt
        # interception if the body is already approaching in the air.
        if (origin, act) != (106, 144) or (dx < 0 and height > 3):
            return 'C', 0
    return window(who, origin, act, gap, height, dx, rc), 0


def routine(r, b):
    return (word(r,b)<<16) | word(r,b+2)


def impact(r, b):
    return (routine(r,b) in GUARD_IMPACT and (r[b+0xe2]&96)==32
            and 0<r[b+0x125]<128)


def window(who, origin, enemy, gap, height, delta, rc):
    # Avoid pressing between cancels (normal -> special, jump -> normal).
    # Never assume that the same ACT identifies the same move on different characters.
    same = origin == enemy
    special = 128 <= origin < 240 and 0 <= enemy-origin <= 3
    if not (special or same and 98<=origin<=116):
        return None
    ceiling={IORI:82, DAIMON:56, CHIZURU:28}[who]
    if height < -4 or height>ceiling or delta>2 or not 0<gap:
        return None
    # Keep a larger reach only on a committed rising/descending attack.
    # Further out, let the original low probe or defensive policy act.
    air = height>3
    reach = {IORI:92 if air else 62, DAIMON:76 if air else 57,
             CHIZURU:57 if air else 52}[who]
    if not special and (air or gap>46):
        return None
    if gap>reach:
        return None
    # RC is sampled AFTER the previous game tick. This pad takes effect next tick.
    edge=3 if gap>70 else 4
    if 2<=rc<=edge:
        return 'C'
    return None


class AfterGuard:
    def __init__(self,who):
        self.who=who
        self.seen=False
        self.block=None
        self.active=None
        self.events=[]
        self.hold=None
        self.covers=[]
        self.last_gap=None
        self.label=''
        self.outcome=None

    def end(self,why):
        self.active['reason']=why
        self.outcome=self.active
        self.active=None
        self.option=None

    def next(self,m,f):
        """Return a pad override, including neutral 0, or None for the normal policy."""
        r,a,b=m.r,m.me,m.them
        self.label=''
        self.outcome=None
        gap=m.gap()
        dx=0 if self.last_gap is None else gap-self.last_gap
        self.last_gap=gap
        x,y=word(r,a+114),word(r,b+114)
        us,them=hp(r,a),hp(r,b)
        touched=impact(r,a)
        if touched and not self.seen:
            self.hold=None
            if self.active:self.end('new_block')
            self.block=dict(block=f-1,defense=hex(routine(r,a)),origin=y,contact_gap=gap)
            self.events.append(self.block)
        self.seen=touched
        if not min(us,them) or r[a+112]!=self.who or not (0<us<=104 and 0<them<=104):
            self.block=None
            self.hold=None
            if self.active:self.end('terminal')
            return None
        if self.hold:
            if (f < self.hold['until'] and y == self.hold['act']
                    and us == self.hold['hp'] and x < 250):
                if self.hold['guard']=='roll':
                    self.label='防破防  /  前 AB'
                    return mask('6AB') if m.face() else mask('4AB')
                self.label='多段續守  /  蹲防'
                return mask('1') if m.face() else mask('3')
            self.hold=None
        if self.block:
            # This low-pressure reserve is sampled on block, before the
            # follow-up becomes visible. Waiting for ACT 149 is too late
            # for guard-cancel AB. Never spend a stock on an unblocked hit.
            if (self.who==IORI and r[b+112]==CHRIS and touched and
                    self.block['origin']==y==147 and gap<=50 and
                    r[a+0x146]<12 and r[a+0x1e2]>0 and f==self.block['block']+1):
                self.hold=dict(**self.block,foe=CHRIS,act=y,send=f,until=f+2,hp=us,
                               gap=gap,guard='roll',reserve=r[a+0x146])
                self.covers.append(self.hold)
                self.block=None
                self.label='防破防  /  前 AB'
                return mask('6AB') if m.face() else mask('4AB')
            # Stop reaches zero one tick before the engine enters GUARD_STUN.
            if touched or (routine(r,a) in GUARD_IMPACT and r[a+0x125]==0):return None
            if routine(r,a)!=GUARD_STUN or (r[a+0xe2]&96)!=32 or f-self.block['block']>52:
                self.block=None
                return None
            rc=signed(r,a+0xd2)
            if not 2<=rc<=4 or any(0<r[p+0x125]<128 for p in (a,b)):
                return None
            height=signed(r,a+38)-signed(r,b+38)
            foe=r[b+112]
            key,ticks=response(self.who,foe,self.block['origin'],y,gap,height,dx,rc)
            if key=='low':
                self.hold=dict(**self.block,foe=foe,act=y,send=f,until=f+ticks,hp=us,
                               gap=gap,guard='low',reserve=r[a+0x146])
                self.covers.append(self.hold)
                self.block=None
                self.label='多段續守  /  蹲防'
                return mask('1') if m.face() else mask('3')
            if key is None:return None
            self.active=self.block
            self.block=None
            self.active.update(send=f,rc=rc,gap=gap,height=height,enemy_act=y,move=key,
                               enemy_hp=them,hp=us,started=None,hits=[],retry=None)
            self.option=ConfirmC(m) if self.who==CHIZURU else None
        if not self.active:return None
        z=self.active
        age=f-z['send']
        hits=z['hits']
        if us<z['hp'] or x>=250 or x in (51,52,53,118):
            self.end('interrupted')
            return None
        if not z['started'] and x in (98,99):
            z['started']=f-1
        if impact(r,b):
            self.end('guarded')
            return None
        if them<z['enemy_hp']:
            count=m.sample()[5]
            if count!=len(hits)+1 or (r[b+0xe2]&96)!=96:
                self.end('not_combo')
                return None
            hits.append(dict(f=f-1,act=x,damage=z['enemy_hp']-them,combo=count,gap=gap))
            z['enemy_hp']=them
            if len(hits)==1:
                grounded=not r[b+0x1d7] and abs(signed(r,a+38)-signed(r,b+38))<=3
                if x!=98 or not grounded:
                    self.end('single_far_air')
                    return None
                if self.who==DAIMON:
                    # His native CloseConfirm consumes this ACT 98 damage edge.
                    self.end('daimon_handoff')
                    return None
                if self.who==IORI and gap>47:
                    self.end('single_outside_6A')
                    return None
                self.face=m.face()
            if len(hits)==(5 if self.who==IORI else 3):
                self.end('complete')
                return None
        if (not hits and age>21) or age>118:
            self.end('miss' if not hits else 'timeout_release')
            return None
        if hits and self.face!=m.face():
            self.end('crossed')
            return None
        if age>=6 and not z['started']:
            # Allow one fresh button edge only if the command was swallowed
            # and the same recovery still exists. No second attack after an ACT.
            if (z['retry'] is None and age==6 and x in (0,21,22,23,30,31,36,37)
                    and y==z['enemy_act'] and gap<=48 and not hits):
                z['retry']=f
                self.label='確反  /  補按 C'
                return 2
            if z['retry'] is None or age>9:
                self.end('no_attack')
                return None
            return 0
        self.label='防後確反  /  站 C'
        if self.option is not None:
            pad=self.option.next(m)
            if pad is None:
                # End of buffered keys precedes the seal's actual damage by
                # about 36 ticks. Do not let the neutral policy start another route.
                if (len(hits)==2 and self.option.route.endswith(('_seal','_nor'))
                        and x>=128 and age<98):
                    self.label='確反  /  零技' if self.option.bar else '確反  /  祝詞'
                    return 0
                self.end('route_release')
                return None
            if hits:self.label='確反  /  '+('前 A → 零技' if self.option.bar else '前 A → 祝詞')
            return pad
        if not hits:return 2 if age<2 else 0
        t=f-hits[0]['f']
        self.label='確反  /  近 C → 前 A'
        if t<9:
            return (mask('6A' if t==4 else '6') if self.face else
                    mask('4A' if t==4 else '4')) if t>=4 else 0
        for i,edge in enumerate(FINISH,2):
            if edge-6<=t<edge+6:
                # Motions may overlap startup. Only commit the punch on a confirmed hit.
                if t>=edge and (len(hits)<i or hits[i-1]['act']!=(179,142,146)[i-2]):
                    self.end('unconfirmed')
                    return None
                self.label='確反  /  重葵花 '+str(i-1)
                k=mask('2' if t<edge-3 else '1' if t<edge else '4C' if t<edge+4 else '4')
                return k if self.face else flip(k)
        return 0
