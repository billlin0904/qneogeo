"""Local level-8 Kyo branches after a *visible* ACT 69 landing recovery.

This runs in the ordinary-knockdown experiment only. The defender's AB pulse
is clocked externally, never exposed to the player. Frame 0 denotes the first
observable ACT 69, not the unobserved time at which Kyo pressed the buttons.
"""
from pathlib import Path
import sys
from collections import deque
from types import SimpleNamespace
from dataclasses import replace

V1=Path(__file__).resolve().parent.parent/'ordinary_knockdown_gate_v1'
if str(V1) not in sys.path:sys.path.insert(0,str(V1))
import ordinary_trial as tr
from ordinary_trial import r, v, rx, GROUND, BLOCK, IDLE, COLS

AB_OPTIONS=('ab_dash','ab_brake','ab_wave')

def kyo_pad(t,age,ab_at,reply,p,q):
    """Script clock only. Kyo can move 23 frames after ACT 69 begins."""
    if age is None:return 257 if t==ab_at else 0
    if reply=='jump':
        return 16 if 15<=age<=26 else 0 if age<15 else v.guard(q,p)
    edge={'jab':18,'dp_a':18,'dp_c':18,'front_roll':22,'back_roll':22,
          'late_jab':23,'fuzzy':23}.get(reply,18)
    return rx.response(reply,age,edge,p,q)

class Recovery:
    """Deterministic policy. Only the chosen option + current/past fighter state."""
    def __init__(self,mode):
        self.mode=mode
        self.start=self.roll=self.catch=self.dp_run=None
        self.front=self.wave_f=None
        self.stop=False
        self.checks=0
        self.errors=[]
        self.dash=self.braked=self.walk=False
        self.entry=None
        self.executed=False
        self.roll_run=None

    def pad(self,age,p,q):
        key,cmd=self._pad(age,p,q)
        if self.roll is None or self.front:return key,cmd
        dt=age-self.roll
        gap=abs(p.x-q.x)
        f=128 if p.x<q.x else 64
        if dt==0:self.near=gap<=55
        if cmd=='standC' and dt<24:
            self.catch=None
            return f,None
        if dt<21:
            if self.near:return (32 if dt<2 else 0 if dt in (4,5) else f),None
            if gap>36 and p.animation in (45,46):return f,None
        return key,cmd

    def _pad(self,age,p,q):
        f=128 if p.x<q.x else 64
        gap=abs(p.x-q.x)
        can=p.animation in GROUND and p.hitstop<=0
        guard=v.guard(p,q)

        def issue(key,expected=None,move=None):
            if expected is not None:
                self.checks+=1
                if (key&192)!=expected:
                    self.errors.append([age,key,expected])
            return key,move
        def dash(n):
            return issue(0) if n in (2,3) else issue(f,f)
        def block():
            return issue(guard,192-f)

        if self.start is None:
            if q.animation!=69:return block()
            if not can:return issue(0)  # avoid priming crouch before the dash edge
            self.start=age
            self.entry=gap
            self.wave_f=f
        n=age-self.start
        if p.animation in (45,46):self.dash=True
        if self.mode=='ab_wave':
            if n<3:return issue(32)
            if n<6:return issue(32|self.wave_f,f)
            if n<10:return issue(1|self.wave_f,f)
            return block()
        if self.catch is not None:return block()
        if self.roll is None and 51<=q.animation<=56:
            self.roll=age
            self.front=q.animation<=53
        if self.roll is not None:
            d=age-self.roll
            if 21<=d<=25 and can and gap<=(64 if p.animation in (45,46) else 55):
                self.catch=age
                return issue(2,move='standC')
            if d>=26:return block()
            if self.front and d<9:return issue(0)
            if gap<=36:return issue(32)
            if self.roll_run is None:self.roll_run=age
            return dash(age-self.roll_run)
        if 128<=q.animation<=133:
            self.stop=True
            # After a whiff, chase the descending opponent. An actual block
            # uses the same guarded DP follow-up as normal knockdown pressure.
            if q.animation in (130,131) and can:
                if self.dp_run is None:self.dp_run=age
                if gap>32:return dash(age-self.dp_run)
                return issue(0)
            if q.animation in (132,133) and can and gap<=55:
                self.catch=age
                return issue(2,move='standC')
            return block()
        if q.animation in (3,4,7,8,11,12,15,16,17,19) or q.animation in range(80,128):
            self.stop=True
        if self.mode=='ab_brake' and not self.stop:
            # A dash locks in and would eat the jab even with back held.
            if n<7:return issue(f,f)
            self.braked=True
            self.stop=True
        if self.stop or n>=52 or not can:return block()
        if self.mode=='ab_dash' and gap<=43:
            if q.animation==69:return issue(32)
            if q.animation in IDLE:
                self.stop=True
                return issue(288,move='crouchB')
            return block()
        return dash(n)

    def note(self,a):
        if a.animation in (45,46):self.dash=True
        if a.animation==1:self.walk=True
        if self.mode=='ab_dash':
            self.executed |= self.dash and a.animation==97
        elif self.mode=='ab_brake':
            self.executed |= self.walk and self.braked and a.animation in (21,22,23,24,25,26,27,29,30,31,33,34,35,36,37)
        else:
            self.executed |= a.animation==153

def branch(x,mode,reply,cache=False,debug=False):
    from spacing import SpacedRekka as DirectRekka
    assert mode in ('reference',)+AB_OPTIONS and reply in COLS
    s=int(x['seat'])-1
    p,q=v.restore(tr.state(x),x['hit_ram'],s)
    assert p.animation==131 and r.c.ram()[0x84e2-512*s]==0
    ref=mode=='reference'
    wake=v.Wake(98,r.c.ram,SimpleNamespace(observe=lambda *args:None))
    wake.last_damage=(-1,131)
    policy=Recovery(mode)
    rt=tr.Route()
    rt.spaced_low=True
    punish=tr.Follow(26,1)
    history=deque(maxlen=40)
    tech=first=first_act=press=kind=onset=observer_t=None
    observed='other'
    seen_guard=False
    cut=False
    rush=[]
    events=[]
    stable=0
    h0=p.hp,q.hp
    terminal=knock=direct=False
    buttons=0
    for t in range(550):
        if q.animation==69 and tech is None:tech=t
        age=t-tech if tech is not None else None
        if age is not None and q.animation!=69 and first is None:first=age
        # Observe the first active response or, while still unknown, an
        # actual guard contact. Holding a direction is never an observation.
        if first is not None and not cut and observed=='other':
            label=tr.observe(q.animation)
            if age-first>2 and label not in ('stand','crouch','other'):cut=True
            if age-first<=2 and label not in ('stand','crouch','other'):
                observed=label;observer_t=age
            elif age<=60 and q.routine in BLOCK and q.contact_flags&0x60==0x20:
                if q.animation==33:label='crouch'
                if label in ('stand','crouch'):
                    observed=label;observer_t=age;seen_guard=True
        if first is not None and onset is None and q.animation not in IDLE and age-first<=8:
            onset=q.animation

        launch=None
        # As in v1, A is the signed ordinary module with a neutral local
        # fallback. The signed module relinquishes its inputs on ACT 69.
        if ref or tech is None:
            key=wake.pad(t,p,q,False)
            pad=key if key is not None else 0
        else:
            pad,launch=policy.pad(age,p,q)
            if launch:
                press=t;kind=launch
                if kind=='standC' and policy.roll is not None and not policy.front:
                    rt=DirectRekka()
                    direct=True
                else:
                    rt=tr.Route()
                    rt.spaced_low=True
                events.append([age,'input',kind,abs(p.x-q.x)])
        if press is not None and t-press<len(tr.normal_inputs(kind)):
            pad=tr.normal_inputs(kind)[t-press]
        pad=tr.Route.low_stance(t,press,kind,p,q,pad)
        combo=rt.pad(t,p,q,False)
        if combo is not None:pad=combo
        if not ref and (punish.blocked or p.routine in BLOCK and 128<=q.animation<=131):
            pad=punish.pad(t,p,q)
        if pad&771:buttons+=1
        if debug and age is not None:print(age,p.animation,q.animation,p.x,q.x,pad,p.hp,q.hp)
        # Opponent commands always generated AFTER the Iori decision.
        (a,b),ram=v.step(s,pad,kyo_pad(t,age,int(x['ab_at']),reply,p,q))
        a=replace(a,hp=r.hp(a,ram,s));b=replace(b,hp=r.hp(b,ram,1-s))
        if s:
            ram=bytearray(ram)
            ram[0x8100:0x8300],ram[0x8300:0x8500]=ram[0x8300:0x8500],ram[0x8100:0x8300]
        if tech is not None:
            policy.note(a)
            if a.animation!=p.animation and first_act is None and 80<=a.animation<200:first_act=a.animation
            for name,y,z,act in [('dealt',q,b,a.animation),('taken',p,a,b.animation)]:
                if z.hp<y.hp:events.append([age+1,name,act,y.hp-z.hp])
                if z.routine in BLOCK and y.routine not in BLOCK:events.append([age+1,name+'_guard',act,abs(p.x-q.x)])
            if b.hp<q.hp and b.routine not in BLOCK:cut=True
        if direct and b.hp<q.hp:rush.append([age+1,a.animation,abs(a.x-b.x),ram[0x84b1]])
        rt.observe(t,press,kind,(p,q),(a,b),ram)
        if ref or tech is None:wake.observe(t,(p,q),(a,b),rt)
        if punish.press is not None:punish.route.observe(t,punish.press,'standC',(p,q),(a,b),ram)
        history.append(tr.frame_data((a,b),ram,tr.relative(pad,p,q)))
        terminal=min(a.hp,b.hp)==0 or ram[0xa83a]==ram[0xa83b]==0
        knock=a.animation==150 and b.hp<q.hp and b.routine not in BLOCK
        stable=stable+1 if age is not None and age>=45 and a.animation in IDLE and b.animation in IDLE and combo is None else 0
        p,q=a,b
        if terminal or knock or stable>=6 or (age is not None and age>=460):break
        if tech is None and q.animation==72:break
    assert terminal or len(history)==40
    ctx=dict(history=list(history),new_knockdown=knock,after_throw=False)
    outcome=(float(a.hp>b.hp)+.5*int(a.hp==b.hp)) if terminal else None
    key=tr.save_handoff(ctx) if cache and not terminal else None
    return dict(family=x['family'],hit_ram=x['hit_ram'],seat=s+1,mode=mode,reply=reply,rise=tech,observed=observed,
        start=policy.start,first_act=first_act,roll=policy.roll,catch=policy.catch,
        end=(age+1 if age is not None else None),hp=[a.hp,b.hp],dealt=h0[1]-b.hp,taken=h0[0]-a.hp,events=events,
        handoff=key,terminal=outcome,reason='terminal' if terminal else 'no_tech' if tech is None else 'knockdown' if knock else 'neutral' if stable>=6 else 'limit',
        executed=tech is not None and (ref or policy.executed),heading_checks=policy.checks,heading_errors=policy.errors,
        direct=direct,rush=rush,crossed=False,entry=policy.entry,buttons=buttons,
        tech_seen=tech is not None,observed_t=observer_t,guard_observed=seen_guard,kyo_onset=first,kyo_act=onset)


