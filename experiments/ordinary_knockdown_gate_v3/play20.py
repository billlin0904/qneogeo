"""P2 Iori, live ordinary down v3. No replay inputs are consumed by Iori."""
from collections import deque
from functools import partial
from pathlib import Path
from types import SimpleNamespace, ModuleType
from hashlib import sha256
import importlib.util
import json, random, sys, subprocess

HERE=Path(__file__).resolve().parent
LAB=Path("F:/Source/KOF98-Vision-Lab")
TR=LAB/"training"
sys.path[:0]=[str(TR),str(TR/"live_kyo"),str(HERE.parent/"contact_shadow")]
seal=json.loads((HERE/"seal.json").read_bytes())["hashes"]
digests=json.loads((HERE/"frozen.json").read_bytes())
def checked(data, digest):
    if sha256(data).hexdigest()!=digest:
        raise RuntimeError("Incompatible file, expected "+digest)
    return data

# Load exactly the Stage3 revision used in calibration, leaving the working tree intact.
source=subprocess.check_output(["git","-C",str(LAB),"show","bc05548:training/iori_live_stage3.py"])
checked(source,seal["iori_live_stage3.py@bc05548"])
import fbneo_rollouts
if sys.version_info<(3,11):
    class CompatInt(int):
        @staticmethod
        def from_bytes(data,byteorder="big",*,signed=False):
            return int.from_bytes(data,byteorder,signed=signed)
    fbneo_rollouts.int=CompatInt
m=ModuleType("iori_live_stage3")
m.__file__=str(TR/"iori_live_stage3.py")
sys.modules[m.__name__]=m
exec(compile(source,m.__file__,"exec"),vars(m))
from play_contact import ContactRuntime
from global_evaluator_v1_4 import WakeV14
from iori_live_v3_player import JumpCloseRoute
from probe_iori_sj_f41_punish import GuardedOniyakiRekka
from punish_mask import normal_inputs
from iori_ground_okizeme import GroundOkizeme, kusukaze_chase
from iori_live_pressure import RunningThrowBuffer
import numpy as np
import pygame

for name in ("spacing.py","normal_routes.py","ab_routes.py"):
    checked((HERE/name).read_bytes(),seal[name])
schedule=ModuleType("ordinary_schedule")
path=HERE.parent/"ordinary_knockdown_gate_v1/schedule.py"
exec(compile(checked(path.read_bytes(),seal[path.name]),str(path),"exec"),vars(schedule))
tr=b=SimpleNamespace(Route=JumpCloseRoute,Follow=GuardedOniyakiRekka,normal_inputs=normal_inputs,
                     observe=m.observed_act,throw_seq=kusukaze_chase)
v=SimpleNamespace(guard=fbneo_rollouts.guard, Buffer=RunningThrowBuffer)
GROUND={0,1,2,21,22,23,24,25,26,27,45,46}
FALL={283,284,285,287,288,303,309,311,313,315}
LANDED={326,327,328,329}
WAKE=FALL|LANDED|{72}
BLOCK={0x1d130,0x1d154}
IDLE={0,1,2,21,22,23,24,26,27,29,30,31,33,34,35,36,37,79}

# Live versions of the two sealed decision loops. Yield only the Iori mask and
# consume observed post-step fighters plus the Iori-first RAM view.
OPTIONS=('low','hop_c','throw','bait','hop_d','empty_low','yuri','early_throw')
JUMPS={'hop_c':(122,13,12),'hop_d':(123,15,13),'yuri':(183,23,19)}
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

def ordinary(mode,p,q):
    from spacing import SpacedRekka as DirectRekka
    class EarlyBuffer(v.Buffer):
        # Commit before release only if the visible wake-up and spacing still qualify.
        def pad(self,frame,p,q):
            key=super().pad(frame,p,q)
            if (frame==self.start+5 and self.commit is None and q.animation==72 and not self.done
                    and abs(p.x-q.x)<=52 and p.hitstop<=0):
                self.commit=frame
                self.button=1
                return self.forward|1
            return key
    isthrow=mode in ('early_throw','throw')
    rt=b.Route()
    rt.spaced_low=True
    punish=b.Follow(26,1)
    rise=land=start=move=press=kind=grab=jump_hit=roll=catch=run=None
    held=False
    stable=0
    rush=[]
    events=[]
    seen='other'
    first=first_act=None
    cut=aborted=air=crossed=direct=False
    h0=p.hp,q.hp
    checks=0
    errors=[]
    hop=mode in JUMPS or mode=='empty_low'
    offset=12 if mode=='yuri' else 6
    inputs=0
    triggered=False
    entry=None
    for t in range(550):
        if q.animation in LANDED and land is None:land=t
        if q.animation==72 and rise is None:rise=t
        age=t-rise if rise is not None else -999
        if age>=0 and q.animation!=72 and first is None:first=t
        if first is not None and seen=='other' and not cut:
            if t-first<=2:seen=b.observe(q.animation)
            if (t-first<=34 and q.animation==33 and q.routine in BLOCK
                    and q.contact_flags&0x60==0x20):seen='crouch'
        f=128 if p.x<q.x else 64
        dist=abs(p.x-q.x)
        can=p.animation in GROUND and p.hitstop<=0 and q.animation in WAKE
        block=v.guard(p,q)
        pad=block
        launch=direction=None
        if start is None:
            if hop and land is not None and t>=land+offset:
                if t==land+offset and can:
                    start=t
                    move=f
                    pad=f|16
                    direction=f
                    entry=dist
            elif mode=='low' and 16<=age<=18 and can and dist<=43:
                launch='crouchB'
                start=t
            elif isthrow and ((mode=='early_throw' and age==16) or 20<=age<=21) and can and dist<=52:
                start=t
                buf=(EarlyBuffer if mode=='early_throw' else v.Buffer)(t,f)
                pad=buf.pad(t,p,q)
                direction=f
            elif mode=='bait' and age>=10:
                if can:start=t
            elif age<=(21 if isthrow else 18):
                pad=0
                if can:
                    if dist<=34 or (q.animation in FALL and dist<=43):held=True
                    elif dist>43:held=False
                    if held:
                        run=None
                        pad=32
                    else:
                        if run is None:run=t
                        pad=0 if t-run in (2,3) else f
                        if pad:direction=f
        elif hop and jump_hit is None and press is None and roll is None:
            n=t-start
            if p.y!=q.y and n>=4:air=True
            if (q.x-p.x)*(1 if move==128 else -1)<0:crossed=True
            if n<(8 if mode=='yuri' else 2):
                pad=move|16
                direction=move
            elif mode=='empty_low':
                pad=0
                if n>=10 and air and p.animation in (0,10,24):
                    if dist<=56:launch='crouchB'
                    else:aborted=True
                if aborted or n>=40:
                    launch=None
                    pad=block
            elif mode=='yuri':
                # Hold launch-forward as the new air-back after a real cross.
                pad=0
                if 21<=n<32:
                    if f==move and dist>12:aborted=True
                    if not aborted:
                        pad=move
                        if n>=23 and f!=move and crossed:
                            pad|=256
                            direction=192-f
                if n>=32 or aborted:pad=block
            else:
                _,button,_=JUMPS[mode]
                pad=(2 if mode=='hop_c' else 512) if button<=n<button+3 else 192-f if n<34 else block
        elif isthrow and not buf.done and grab is None:
            pad=buf.pad(t,p,q)
            if pad&3:direction=f
        if grab is not None and t-grab<=67:
            pad=b.throw_seq(t-grab,f)
            if t-grab==67:launch='standC'
        if jump_hit is not None and t-jump_hit==JUMPS[mode][2] and dist<=64:
            launch='standC'
        if 51<=q.animation<=56 and roll is None and age>=0:
            roll=t
            front=q.animation<=53
        if roll is not None and catch is None and t-roll<=29:
            n=t-roll
            direction=None
            launch=None
            pad=(0 if n<15 else f) if front else (0 if n<5 or n in (7,8) else f)
            if 21<=n<=25 and dist<=(64 if p.animation in (45,46) else 55) and p.animation in GROUND and p.hitstop<=0:
                catch=t
                launch='standC'
            elif n>=26:pad=block
            elif pad:direction=f
        if launch:
            press=t
            kind=launch
            if catch==t and not front:
                rt=DirectRekka()
                direct=True
            else:
                rt=b.Route(prior_hits=int(jump_hit is not None))
                rt.spaced_low=True
                rt.jump_c=jump_hit is not None and mode=='hop_c'
            events.append([age,'input',kind,dist])
        if press is not None and t-press<len(b.normal_inputs(kind)):
            pad=b.normal_inputs(kind)[t-press]
            direction=None
        pad=b.Route.low_stance(t,press,kind,p,q,pad)
        combo=rt.pad(t,p,q,False)
        if combo is not None:
            pad=combo
            direction=None
        if (punish.blocked or p.routine in BLOCK and q.animation in (128,129,130,131)):
            pad=punish.pad(t,p,q)
            direction=None
        if direction is not None:
            checks+=1
            if pad&192!=direction:errors.append([age,pad,direction])
        if pad&771:inputs+=1
        (a,z),ram=yield pad
        if z.hp<q.hp and rise is not None:cut=True
        if a.animation!=p.animation and first_act is None and 80<=a.animation<200 and age>=-30:first_act=a.animation
        if a.animation==157 and z.animation in (416,417,424,425) and grab is None:
            grab=t
            events.append([age+1,'throw',a.animation,dist])
        if mode in JUMPS and a.animation==JUMPS[mode][0] and z.hp<q.hp and z.routine not in BLOCK and jump_hit is None:jump_hit=t
        for name,y,w,act in [('dealt',q,z,a.animation),('taken',p,a,z.animation)]:
            if w.hp<y.hp:events.append([age+1,name,act,y.hp-w.hp])
            if w.routine in BLOCK and y.routine not in BLOCK:events.append([age+1,name+'_guard',act,dist])
        if direct and z.hp<q.hp:rush.append([age+1,a.animation,abs(a.x-z.x),ram[0x84b1]])
        rt.observe(t,press,kind,(p,q),(a,z),ram)
        if punish.press is not None:punish.route.observe(t,punish.press,'standC',(p,q),(a,z),ram)
        terminal=min(a.hp,z.hp)==0 or ram[0xa83a]==ram[0xa83b]==0
        knock=a.animation==150 and z.hp<q.hp and z.routine not in BLOCK
        stable=stable+1 if age>=45 and a.animation in IDLE and z.animation in IDLE and combo is None else 0
        p,q=a,z
        if terminal or knock or stable>=6 or age>=460:break
    return seen,knock,grab is not None

def recovered(mode,p,q):
    assert q.animation==69
    from spacing import SpacedRekka as DirectRekka
    policy=Recovery(mode)
    rt=tr.Route()
    rt.spaced_low=True
    punish=tr.Follow(26,1)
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
        if (punish.blocked or p.routine in BLOCK and 128<=q.animation<=131):
            pad=punish.pad(t,p,q)
        if pad&771:buttons+=1
        (a,b),ram=yield pad
        if tech is not None:
            policy.note(a)
            if a.animation!=p.animation and first_act is None and 80<=a.animation<200:first_act=a.animation
            for name,y,z,act in [('dealt',q,b,a.animation),('taken',p,a,b.animation)]:
                if z.hp<y.hp:events.append([age+1,name,act,y.hp-z.hp])
                if z.routine in BLOCK and y.routine not in BLOCK:events.append([age+1,name+'_guard',act,abs(p.x-q.x)])
            if b.hp<q.hp and b.routine not in BLOCK:cut=True
        if direct and b.hp<q.hp:rush.append([age+1,a.animation,abs(a.x-b.x),ram[0x84b1]])
        rt.observe(t,press,kind,(p,q),(a,b),ram)
        if punish.press is not None:punish.route.observe(t,punish.press,'standC',(p,q),(a,b),ram)
        terminal=min(a.hp,b.hp)==0 or ram[0xa83a]==ram[0xa83b]==0
        knock=a.animation==150 and b.hp<q.hp and b.routine not in BLOCK
        stable=stable+1 if age is not None and age>=45 and a.animation in IDLE and b.animation in IDLE and combo is None else 0
        p,q=a,b
        if terminal or knock or stable>=6 or (age is not None and age>=460):break
        if tech is None and q.animation==72:break
    return observed,knock,False

class Memory:
    def __init__(self, arm):
        path=HERE/arm/"policy.json"
        data=json.loads(checked(path.read_bytes(),digests[arm]))
        self.names=data["options"]
        self.base=np.array(data["weights"])
        self.mat=np.array(data["matrix"])
        assert tuple(data["columns"])==schedule.LABELS[:-1]
        assert self.mat.shape==(len(self.names),8)
        self.counts=np.zeros((1,8))
        self.mass=np.zeros(1)

    def choose(self, rng):
        q,lam,pi,cov=schedule._policy(self.counts,self.mass,self.mat,self.base)
        u=rng.random()
        name=self.names[int(schedule._draw(pi,np.array([u]))[0])]
        return name, dict(u=u,weights=dict(zip(self.names,pi[0].tolist())),q=q[0].tolist(),
                          mixing=float(lam[0]),coverage=float(cov[0]))

    def record(self,reply):
        self.mass*=schedule.GAMMA
        self.mass+=1
        self.counts*=schedule.GAMMA
        if reply in schedule.LABELS[:-1]:
            self.counts[0,schedule.LABELS.index(reply)]+=1


class DizzySuper(JumpCloseRoute):
    """Keep 6A even at low HP. The normal early 5C super buffer can yield 236A here."""
    def _buffer_super(self,first_frame,required_hits,p,q):
        if required_hits==2:
            super()._buffer_super(first_frame,required_hits,p,q)


class DizzyPunish:
    """Take over a visible stun once, then require real hits for every cancel."""
    STUN = (71, 0x019B8E)
    READY = {0,1,2,21,22,23,45,46}
    CLOSE = 40
    HOP_MIN = 35
    # Remaining health at the grounded link, after any jump damage.
    SAVE_STOCK = 26

    @classmethod
    def visible(cls,q):
        return (q.animation,q.routine)==cls.STUN and q.hp>0

    def __init__(self,t):
        self.start=t
        self.run=self.hop=self.air_hit=self.press=self.route=None
        self.super_sent=None
        self.finished=False

    def pad(self,t,p,q,stock):
        if self.finished or min(p.hp,q.hp)<=0 or t-self.start>360:
            return None
        gap=abs(p.x-q.x)
        forward=128 if p.x<q.x else 64
        if self.press is not None:
            # The rest of the string belongs to the hit-confirm tracker.
            if self.route.aborted:
                return None
            if not self.route.hits:
                return 0 if t-self.press<=21 else None
            # Do not let the neutral policy buffer guards or normals during
            # Ya Otome. Release on its last impact or a failed transition.
            if self.super_sent is not None:
                return 0 if t-self.super_sent<=7 or 160<=p.animation<=166 else None
            key=self.route.pad(t,p,q,False)
            if key is not None and getattr(self.route,"super_spent",False):
                # Finish all three frames of the existing super punch.
                if t-self.route.super_motion==14:
                    self.super_sent=t
            if key is None and not self.route.aborted:
                # Last rekka input ends before impact. Keep observing until
                # ACT 150 so the usual knockdown policy can take over again.
                if len(self.route.hits)<len(self.route.animations):
                    return 0
            return key
        if self.air_hit is not None:
            # Hitstop is included in the measured landing link.
            if t-self.air_hit<12:
                return 0
            if t-self.air_hit!=12 or gap>55:
                return None
        elif self.hop is not None:
            # On contact the reaction routine switches one step before
            # HP and the combo counter update. Keep observing the committed
            # hop, but never send the ground follow-up without a real hit.
            age=t-self.hop
            if age<2:
                return 16|forward
            if age>32:
                return None
            return 2 if 12<=age<15 and p.y<q.y and self.visible(q) else 0
        elif not self.visible(q):
            return None
        elif p.animation in (24,47):
            # Turning around or braking the approach takes several frames.
            return 0
        elif p.animation not in self.READY or p.hitstop>0:
            return None
        elif gap>self.CLOSE:
            if q.reaction_counter<9 or t-self.start>90:
                return None
            if self.run is None:
                self.run=t
            return 0 if t-self.run==1 else forward
        elif q.reaction_counter>=self.HOP_MIN and q.hp>7:
            # A two-frame 9 from crouch may only stand up. Release until
            # actually standing and brake a running approach before jumping.
            if p.animation!=0:
                return 0
            self.hop=t
            return 16|forward
        elif q.reaction_counter<7:
            return None

        from spacing import SpacedRekka
        self.press=t
        use_stock=0<stock<=5 and q.hp>self.SAVE_STOCK
        self.route=(DizzySuper if use_stock else SpacedRekka)(prior_hits=int(self.air_hit is not None))
        return 2

    def observe(self,t,before,after,ram):
        p,q=before
        a,b=after
        if a.hp<p.hp or b.routine in BLOCK or min(a.hp,b.hp)<=0:
            self.finished=True
        elif self.super_sent is not None and a.animation==166 and b.hp<q.hp:
            self.finished=True
        elif self.route is not None:
            self.route.observe(t,self.press,"standC",before,after,ram)
        elif self.hop is not None and self.air_hit is None and b.hp<q.hp:
            if a.animation==122 and ram[0x84b1]==1:
                self.air_hit=t
            else:
                self.finished=True


class OrdinaryWake(WakeV14):
    # One normal LivePressure hop cooldown. A tech pushes both fighters
    # straight back into the 80..110 approach band on the next walk-in.
    TECH_HOP_COOLDOWN = 85
    # At this spacing a second forward tap can lock Iori into ACT 45/46
    # before Kyo's crouching normal is visible. Keep the first tap held.
    WALK_IN_GAP = 100
    WALK_IN_WATCH = 10
    # Only break a sustained, stationary crouch in the gap between the
    # balanced approach limit and the distance needed to commit a fireball.
    STALEMATE_FRAMES = 48
    # The original throw path accepts 54..104 but at a walk-to-dash
    # transition near 100 it can brake before the grab becomes active.
    THROW_ENTRY = 84
    WALK_TIMEOUT = 80
    # A neutral hop can be hit several frames AFTER the advance input.
    # Evaluate the approach before LivePressure commits to UP, not at ACT 7.
    HOP_FEINT = (18, 26)
    HOP_RETRY = 85
    ANTI_AIR_BACKOFF = 300
    # A feint is not a throw confirm. Probe with one continuous walk,
    # then brake outside throw range. Keep this RNG off the wake-up stream.
    PROBE_GAP = (84, 96)
    PROBE_WALK_LIMIT = 10
    PROBE_GUARD = 24
    PROBE_THROW_RETRY = 36

    def __init__(self,seed,ram,session,runtime):
        super().__init__(seed,ram,session=session,runtime=runtime)
        self.draw=random.Random(131000+seed)
        self.pending_v3=self.active_v3=None
        self.dizzy=None
        self.dizzy_claimed=False
        self.tech_until=self.tech_stop_until=-1
        self.followed_kyo=None
        self.idle_last=self.idle_x=self.walk_since=self.release_since=None
        self.idle_frames=0
        # Keep approach timing independent of the frozen wake-up lottery.
        self.feint_rng=random.Random(192000+seed)
        self.probe_rng=random.Random(193000+seed)
        self.probe_gap=self.probe_stop=None
        self.hop_until=self.feint_until=-1
        self.feint_last=None
        self.runtime.ordinary_owner=self

    def _after_hop_check(self,frame,p,q,side,gap):
        """Only a continuous SAFE feint can enter here. Never send a second 6."""
        if (self.runtime.reading.mode!="SAFE" or not 54<=gap<=124
                or q.animation not in (0,1,2,21,22,23,24,26,27)
                or self.balanced_start is not None or self.run_start is not None):
            return None
        # The old 54..104 neutral throw fires at the end of the guard or
        # just a few walking frames later. Veto only that neutral initiation.
        self.next_dash_throw=max(self.next_dash_throw,frame+self.PROBE_THROW_RETRY)
        if self.probe_gap is None:
            self.probe_gap=self.probe_rng.randint(*self.PROBE_GAP)
        if (self.probe_stop is None and gap>self.probe_gap
                and frame-self.feint_until<self.PROBE_WALK_LIMIT and q.animation in (21,23)):
            self.feint_last=(frame,side)
            self.runtime.note="neutral_probe_walk"
            return side
        if self.probe_stop is None:
            self.probe_stop=frame
        if frame-self.probe_stop<self.PROBE_GUARD:
            self.feint_last=(frame,side)
            self.runtime.note="neutral_probe_brake"
            return v.guard(p,q)
        # Do not queue a delayed dash on another timer. If still ahead and
        # Kyo keeps waiting, leave footsies to Stage3 without the run throw.
        if p.hp>q.hp and q.animation in (21,23):
            self.feint_last=(frame,side)
        return None

    def _vary_neutral_hop(self,frame,p,q):
        """Against a waiting Kyo, check the approach on foot before committing."""
        side=fbneo_rollouts.RIGHT if p.x<q.x else fbneo_rollouts.LEFT
        continuing=self.feint_last==(frame-1,side)
        self.feint_last=None
        if ((p.character,q.character)!=(27,0) or frame<self.tech_until
                or self.started is not None or self.pressure is not None or self.trial is not None
                or self.active_v3 is not None or self.pending_v3 is not None
                or min(p.hp,q.hp)<=0 or max(p.hitstop,q.hitstop)>0
                or p.animation not in (0,1,2,21,22,23) or abs(p.y-q.y)>3):
            return None
        gap=abs(p.x-q.x)
        # The opponent can finish the DP motion as we release the check.
        # Cover startup and active frames, then let the existing punish take over.
        if continuing and q.animation in (128,129,130,131) and gap<=124:
            self.feint_last=(frame,side)
            self.runtime.note="neutral_hop_dp_guard"
            return v.guard(p,q)
        if continuing and frame<self.feint_until and 54<=gap<=124 and q.animation in IDLE:
            self.feint_last=(frame,side)
            self.runtime.note="neutral_hop_feint"
            return v.guard(p,q)
        if continuing and frame>=self.feint_until:
            response=self._after_hop_check(frame,p,q,side,gap)
            if response is not None:
                return response
        if not 80<=gap<=110 or frame<self.next_hop:
            return None
        # LivePressure would jump as soon as a walk crosses 110 against
        # ACT 21/23. Suppress that entire pass, including a stand transition.
        # Keep ordinary hops against mobile players unless one was punished.
        if not (q.animation in (21,23) and gap>104 or frame<self.hop_until):
            return None
        self.next_hop=max(self.next_hop,frame+self.HOP_RETRY,self.hop_until)
        if (self.runtime.reading.mode!="SAFE" or q.animation not in (21,23)
                or self.balanced_start is not None or self.run_start is not None):
            return None
        self.feint_until=frame+self.feint_rng.randint(*self.HOP_FEINT)
        self.probe_gap=self.probe_stop=None
        self.feint_last=(frame,side)
        self.followed_kyo=self.starter=None
        self.aerial_confirm=False
        self.runtime.note="neutral_hop_feint"
        return v.guard(p,q)

    def _break_stalemate(self,frame,p,q):
        # This hook is downstream of combo, landing guard and anti-air. A
        # skipped frame invalidates the read, including during a side switch.
        side=fbneo_rollouts.RIGHT if p.x<q.x else fbneo_rollouts.LEFT
        gap=abs(p.x-q.x)
        same=self.idle_last==(frame-1,q.x,side)
        if not same:
            self.idle_frames=0
            self.walk_since=self.release_since=None
        self.idle_last=None
        if ((p.character,q.character)!=(27,0) or q.animation!=23
                or self.runtime.reading.mode!="BALANCED" or p.hp>q.hp
                or frame<max(self.tech_until,self.next_dash_throw)
                or self.started is not None or self.pressure is not None or self.trial is not None
                or self.active_v3 is not None or self.pending_v3 is not None
                or min(p.hp,q.hp)<=0 or max(p.hitstop,q.hitstop)>0
                or abs(p.y-q.y)>3 or p.animation not in (0,1,2,21,22,23,24,25,26,27)):
            return None
        if self.walk_since is None:
            if not 120<gap<m.KyoZoning.fast_at:
                return None
            self.idle_last=(frame,q.x,side)
            self.idle_frames=self.idle_frames+1 if self.idle_x==p.x else 1
            self.idle_x=p.x
            if self.idle_frames<self.STALEMATE_FRAMES:
                return None
            self.walk_since=frame
        if frame-self.walk_since>=self.WALK_TIMEOUT or not 54<=gap<m.KyoZoning.fast_at:
            return None
        self.idle_last=(frame,q.x,side)
        self.starter=self.balanced_start=self.run_start=self.followed_kyo=None
        self.aerial_confirm=False
        if gap>self.THROW_ENTRY:
            self.runtime.note="break_crouch_walk"
            return side
        # Release the walk before the existing 66 -> 63214 -> 6+A/C buffer.
        if self.release_since is None:
            self.release_since=frame
        if frame-self.release_since<2:
            self.runtime.note="break_crouch_release"
            return 0
        self.idle_last=None
        key=GroundOkizeme.begin_neutral_throw(self,frame,p,q)
        if key is not None:
            self.runtime.note="break_crouch_throw"
        return key

    def begin_neutral_throw(self,frame,p,q):
        # A walking Kyo can stop just outside 2B range, then crouch to jab
        # or sweep. Avoid buffering 66 into the startup. The normal controller
        # still owns anti-air, throws already committed, routes and wakeups.
        if (frame<self.tech_until and (p.character,q.character)==(27,0)
                and self.started is None and self.pressure is None and self.trial is None
                and p.animation in GROUND and abs(p.y-q.y)<=3 and abs(p.x-q.x)<=90
                and (q.animation in (21,106,115) or
                     (q.animation==0 and frame<self.tech_stop_until))):
            self.balanced_start=self.run_start=self.starter=None
            self.aerial_confirm=False
            self.runtime.note="tech_ground_guard"
            return v.guard(p,q)
        approach=self._break_stalemate(frame,p,q)
        if approach is not None:
            return approach
        feint=self._vary_neutral_hop(frame,p,q)
        if feint is not None:
            return feint
        return self._neutral_approach(frame,p,q)

    def _neutral_approach(self,frame,p,q):
        # Only the ordinary short approach. Never replace a committed route,
        # a post-tech decision, or the wake-up solver's chosen inputs.
        if (frame<self.tech_until or (p.character,q.character)!=(27,0)
                or self.started is not None or self.pressure is not None or self.trial is not None
                or self.active_v3 is not None or self.pending_v3 is not None
                or abs(p.y-q.y)>3 or abs(p.x-q.x)>self.WALK_IN_GAP
                or p.animation not in GROUND or max(p.hitstop,q.hitstop)>0):
            self.followed_kyo=None
            return super().begin_neutral_throw(frame,p,q)

        forward=fbneo_rollouts.RIGHT if p.x<q.x else fbneo_rollouts.LEFT
        held=self.followed_kyo==(frame-1,forward)
        if self.followed_kyo is not None:
            last,side=self.followed_kyo
            # Briefly cover a walk-to-idle transition, then require actual
            # crouch startup or a low attack. Held crouch is not a trigger.
            if (side==forward and 0<frame-last<=self.WALK_IN_WATCH
                    and (q.animation in (21,106,115) or (q.animation==0 and frame-last<=3))):
                self.balanced_start=self.run_start=self.starter=None
                self.aerial_confirm=False
                self.runtime.note="approach_brake"
                return v.guard(p,q)
            self.followed_kyo=None

        pad=super().begin_neutral_throw(frame,p,q)
        if (q.animation==1 and self.runtime.note=="approach_dash"
                and (pad==forward or (pad==0 and held))
                and (self.balanced_start is not None or self.run_start is not None)):
            self.followed_kyo=(frame,forward)
            # Only extend a held direction. Re-pressing after an actual
            # release would accelerate the dash we are trying to avoid.
            # The upstream distance check still selects 2B in range.
            if pad==0:
                self.runtime.note="approach_walk"
                return forward
        return pad

    def trial_pad(self,t,p,q):
        # A finished wake-up child waits for BOTH fighters to be neutral.
        # A stunned opponent never satisfies that condition during the stun.
        if not DizzyPunish.visible(q):
            self.dizzy_claimed=False
        elif (self.dizzy is None and not self.dizzy_claimed and p.character==27
              and p.hp>0 and p.hitstop<=0 and p.animation in DizzyPunish.READY
              and p.routine not in BLOCK and abs(p.y-q.y)<=3):
            if self.active_v3 is not None:
                self.active_v3.close()
            self.pending_v3=self.active_v3=self.trial=None
            self.started=self.watch_wake=self.option=self.jump=self.throw_buffer=None
            self.grabbed=self.last_damage=self.pressure=self.starter=None
            self.throw_followup_knockdown=self.dashing=self.aerial_confirm=False
            self.run_frame=self.rise_frame=self.run_start=self.balanced_start=self.fireball_start=None
            self.probe_gap=self.probe_stop=self.feint_last=None
            self.dizzy_claimed=True
            self.dizzy=DizzyPunish(t)
            self.session.log("dizzy_punish",frame=t+1,gap=abs(p.x-q.x),hp=q.hp,stock=self.ram()[0x82e2])
        if self.dizzy is not None:
            key=self.dizzy.pad(t,p,q,self.ram()[0x82e2])
            if key is not None:
                self.runtime.note="dizzy_punish"
                return key
            self.dizzy=None
        if self.active_v3 is not None:
            self.runtime.note="ordinary_v3_"+self.move_v3
            return self.v3_pad
        if self.pending_v3 is not None:
            # Do not draw while the two knockdowns still look the same.
            if (t-self.pending_v3>180 or min(q.x,768-q.x)<=40 or
                q.animation not in WAKE|{262,266,286,291,293,307,69} or
                min(p.hp,q.hp)<=0 or self.trial is not None):
                self.pending_v3=None
            elif (q.animation in LANDED|{69,72} or
                  q.animation in FALL and p.animation in GROUND and p.hitstop<=0):
                self.pending_v3=None
                self.arm="ab" if q.animation==69 else "normal"
                name,meta=self.runtime.brains[self.arm].choose(self.draw)
                self.move_v3=name
                self.session.log("ordinary_v3_decision",frame=t,arm=self.arm,action=name,
                                 gap=abs(p.x-q.x),kyo_act=q.animation,**meta)
                self.runtime.note="ordinary_v3_"+name
                self.starter=None
                self.run_start=self.balanced_start=self.fireball_start=None
                self.active_v3=(recovered if self.arm=="ab" else ordinary)(name,p,q)
                self.v3_pad=next(self.active_v3)
                return self.v3_pad
            else:
                return 0
        return super().trial_pad(t,p,q)

    def _observe_tech(self,t,before,after):
        # Wait for both *observed* break animations. A grab attempt or the
        # tech input alone is not evidence that Iori escaped. Do this once,
        # never clear an existing longer cooldown or interrupt a chosen route.
        a,z=after
        if ((a.character,z.character)==(27,0) and (a.animation,z.animation)==(76,75)
                and (before[0].animation,before[1].animation)!=(76,75)):
            self.tech_until=t+1+self.TECH_HOP_COOLDOWN
            self.next_hop=max(self.next_hop,self.tech_until)
        if t+1<self.tech_until and before[1].animation==1 and z.animation==0:
            self.tech_stop_until=t+1+3

    def observe(self,t,before,after,route):
        a,z=after
        self._observe_tech(t,before,after)
        if self.dizzy is not None:
            self.dizzy.observe(t,before,after,self.ram())
            return super().observe(t,before,after,self.dizzy.route)
        # Observe BEFORE LivePressure removes a failed hop. Do not count
        # a wake-up jump, a ground trade, or a punish on the landing route.
        if (self.pressure is not None and (a.character,z.character)==(27,0)
                and before[0].animation in (17,18,19,121,122)
                and a.hp<before[0].hp and z.hp==before[1].hp):
            self.hop_until=t+1+self.ANTI_AIR_BACKOFF
        if self.active_v3 is None:
            super().observe(t,before,after,route)
            if (a.character==27 and z.character==0 and a.animation==131
                    and a.hp>0 and 0<z.hp<before[1].hp and z.routine not in BLOCK
                    and self.trial is None and min(z.x,768-z.x)>40 and self.ram()[0x84e2]==0):
                self.pending_v3=t+1
            return
        if self.arm=="normal" and z.animation==69:
            self.session.log("ordinary_v3_cancel",frame=t+1,reason="visible_recovery")
            self.active_v3.close()
            self.active_v3=None
            self.pending_v3=t+1
            return
        try:
            self.v3_pad=self.active_v3.send((after,self.ram()))
        except StopIteration as stop:
            reply,knock,grab=stop.value
            self.runtime.brains[self.arm].record(reply)
            self.session.log("ordinary_v3_result",frame=t+1,arm=self.arm,action=self.move_v3,
                             reply=reply,rekka=knock)
            self.active_v3=None
            self.started=self.watch_wake=t if knock else None
            self.option=self.jump=self.grabbed=self.last_damage=self.throw_buffer=None
            self.dashing=knock
            self.throw_followup_knockdown=knock and grab
            self.last_response=self.run_frame=self.rise_frame=None
            self.hold_position=self.wake_poke=False

class OpeningYami(m.KyoZoning):
    """Use heavy Yami against a walk-in and recheck after a clean hit."""
    WINDOW = 12
    STEPS = 2
    HOLD = 4
    MIN_GAP = 144
    RECHECK = 90
    FINISH_HP = 10
    FINISH_GAP = 120

    def __init__(self, *, session, **kwargs):
        super().__init__(**kwargs)
        self.session = session
        self.last_step = None
        self.steps = 0
        self.diagonals = 0
        self.heavy_end = None
        self.wave_hp = None
        self.last_clean = None
        self.clean_hits = 0
        self.finish_buffer = False
        self.next_guard_buffer = 0
        self.walk_seen = False
        self.repeat_until = -1
        self.repeat_start = None

    def _repeat_wave(self, frame, p, q, busy):
        # A clean hit grants a recheck. Outside the finish window allow
        # a single chip to renew it, never a series of stationary blocks.
        old_hp = self.wave_hp
        self.wave_hp = q.hp
        if (old_hp is not None and old_hp > q.hp and p.animation == 154
                and p.hp > 0 and q.hp > 0):
            if old_hp - q.hp > 1:
                self.last_clean = frame
                self.clean_hits += 1
                self.repeat_until = frame + self.RECHECK
            elif self.last_clean is not None and frame - self.last_clean < self.interval:
                self.last_clean = None
                self.repeat_until = frame + self.RECHECK
        side = 1 if q.x > p.x else -1
        forward = fbneo_rollouts.RIGHT if side > 0 else fbneo_rollouts.LEFT
        gap = abs(p.x - q.x)
        prev = self.last_step
        self.last_step = frame, q.x, side
        same = prev is not None and prev[0] == frame - 1 and prev[2] == side
        walking = (same and q.animation == 1 and (prev[1] - q.x) * side > 0)
        self.steps = self.steps + 1 if walking else 0
        finish = (self.clean_hits >= 2 and 0 < q.hp <= self.FINISH_HP and p.hp > q.hp)
        # At lethal range, start buffering on release from guard. Require
        # a visible walk-in before actually committing C.
        ready = p.routine in self.neutral_routines
        buffer = finish and p.animation in (30,31,36,37) and p.routine not in BLOCK
        if (busy or not same or min(p.hp,q.hp) <= 0 or p.routine in BLOCK
                or abs(p.y - q.y) > 3 or (not buffer and p.animation not in GROUND and p.animation != 154)
                or max(p.hitstop,q.hitstop) > 0):
            self.repeat_start = None
            self.steps = 0
            return None
        if self.repeat_start is None:
            if p.animation == 154 or not (ready or buffer):
                return None
            if finish:
                if gap < self.FINISH_GAP:
                    return None
                if self.steps < self.STEPS:
                    if not buffer or frame < self.next_guard_buffer:
                        return None
                    self.next_guard_buffer = frame + self.interval
            elif frame > self.repeat_until or self.steps < self.STEPS or gap < self.min_gap:
                return None
            self.repeat_start = frame
            self.finish_buffer = finish
            self.walk_seen = False
            self.started = self.starter = None
            self.forward = forward
        age = frame - self.repeat_start
        if age < 6:
            self.walk_seen |= self.steps >= self.STEPS
            if (q.animation not in (0,1,21,22,23)
                    or gap < (self.FINISH_GAP if self.finish_buffer else self.MIN_GAP)
                    or not (ready or (buffer and age < 3))
                    or (age == 5 and self.finish_buffer and not self.walk_seen)):
                self.repeat_start = None
                return None
            if age < 3:
                return fbneo_rollouts.DOWN
            if age < 5:
                return fbneo_rollouts.DOWN | forward
            self.repeat_until = -1
            self.next_shot = frame + self.interval
            self.session.log("repeat_heavy_yami", frame=frame+1, gap=gap,
                             finish=self.finish_buffer, clean_hits=self.clean_hits)
        if age < 5 + self.HOLD:
            return forward | 2
        self.repeat_start = None
        return None

    def pad(self, frame, p, q, busy):
        # This lives inside zoning, so defense, anti-air and confirms can
        # still preempt it. Never restart a canceled opening in mid-round.
        if frame >= self.WINDOW + self.HOLD or p.character != 27:
            if (p.character,q.character) == (27,0):
                repeat = self._repeat_wave(frame, p, q, busy)
                if repeat is not None:
                    return repeat
            return super().pad(frame, p, q, busy)
        forward = fbneo_rollouts.RIGHT if q.x > p.x else fbneo_rollouts.LEFT
        if self.heavy_end is not None:
            if (frame < self.heavy_end and not busy and p.hp > 0
                    and p.animation in GROUND | {154} and forward == self.forward):
                return self.forward | 2
            self.heavy_end = -1
            return super().pad(frame, p, q, busy)
        if frame >= self.WINDOW:
            return super().pad(frame, p, q, busy)

        # Count actual opponent displacement, not gap shrinkage caused by
        # our own movement. Only already simulated frames are observable.
        side = 1 if q.x > p.x else -1
        gap = abs(q.x - p.x)
        prev = self.last_step
        self.last_step = frame, q.x, side
        advancing = (prev is not None and prev[0] == frame - 1 and side == prev[2]
                     and (prev[1] - q.x) * side > 0 and q.animation in (1, 45, 46)
                     and not busy and abs(p.y - q.y) <= 3 and max(p.hitstop, q.hitstop) <= 0)
        self.steps = self.steps + 1 if advancing else 0
        if prev is None or prev[0] != frame - 1 or side != prev[2]:
            self.diagonals = 0
        # Start the diagonal one frame earlier in the first neutral buffer.
        # Two diagonal frames are needed; just one can give standing C.
        if (self.steps >= self.STEPS and self.diagonals >= 2 and self.started is not None
                and 4 <= frame - self.started <= 6 and self.forward == forward
                and self.button == 1 and gap >= self.MIN_GAP and p.animation in GROUND
                and min(p.hp, q.hp) > 0 and p.routine not in BLOCK):
            self.started = self.starter = None
            self.last_gap = gap
            self.heavy_end = frame + self.HOLD
            self.next_shot = frame + self.interval
            self.session.log("opening_heavy_yami", frame=frame+1, gap=gap, steps=self.steps)
            return forward | 2
        pad = super().pad(frame, p, q, busy)
        if (self.started == frame - 2 and pad == fbneo_rollouts.DOWN
                and gap >= self.min_gap and q.animation == 0):
            pad |= self.forward
        self.diagonals = self.diagonals + 1 if pad == (fbneo_rollouts.DOWN | forward) else 0
        return pad


class TestRuntime(ContactRuntime):
    def __init__(self):
        super().__init__()
        self.root=HERE/"live"
        self.root.mkdir(exist_ok=True)
        self.rounds=20
        self.brains={arm:Memory(arm) for arm in ("normal","ab")}
        self.ordinary_owner=None

    def player(self,session):
        factory=super().player(session)
        factory.__globals__["LiveWake"]=partial(OrdinaryWake,session=session,runtime=self)
        factory.__globals__["YamiBarai"]=partial(OpeningYami,session=session)
        path=session.dir/"policy.json"
        config=json.loads(path.read_bytes())
        config["ordinary_v3"]=dict(stage3="bc05548",trigger="ACT131 mid zero",sha256=digests,
            opening_heavy_yami=dict(window=OpeningYami.WINDOW, steps=OpeningYami.STEPS,
                                    min_gap=OpeningYami.MIN_GAP, hold=OpeningYami.HOLD),
            repeat_heavy_yami=dict(recheck=OpeningYami.RECHECK, finish_hp=OpeningYami.FINISH_HP,
                                   finish_gap=OpeningYami.FINISH_GAP),
            dizzy=dict(state=DizzyPunish.STUN,close=DizzyPunish.CLOSE,
                       hop_min=DizzyPunish.HOP_MIN,save_stock=DizzyPunish.SAVE_STOCK),
            kyo_tech_hop_cooldown=OrdinaryWake.TECH_HOP_COOLDOWN,
            neutral_hop=dict(feint_frames=OrdinaryWake.HOP_FEINT,retry=OrdinaryWake.HOP_RETRY,
                             anti_air_backoff=OrdinaryWake.ANTI_AIR_BACKOFF),
            after_feint=dict(probe_gap=OrdinaryWake.PROBE_GAP,walk_limit=OrdinaryWake.PROBE_WALK_LIMIT,
                             guard=OrdinaryWake.PROBE_GUARD,throw_retry=OrdinaryWake.PROBE_THROW_RETRY),
            stationary_crouch=dict(frames=OrdinaryWake.STALEMATE_FRAMES,entry=OrdinaryWake.THROW_ENTRY,
                                   walk_timeout=OrdinaryWake.WALK_TIMEOUT),
            observer="separate discounted counts",gamma=schedule.GAMMA,cap=schedule.CAP,
            per_response=schedule.PER_RESPONSE,adapter_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        path.write_text(json.dumps(config,indent=2),encoding="utf-8")
        print("ORDINARY V3",digests,flush=True)
        return factory

    def start(self,series,number,ram,raw):
        super().start(series,number,ram,raw)
        pygame.display.set_caption("KOF98 | Human Kyo vs AI Iori | Ordinary v3 | 20 rounds")

    def status(self,default):
        owner=self.ordinary_owner
        if owner is not None and owner.active_v3 is not None:
            return "普通倒地 v3  "+("AB 受身" if owner.arm=="ab" else "正常起身")+"  "+owner.move_v3
        return super().status(default)

def main():
    rt=TestRuntime()
    from play_live_lex import main as play
    sys.argv[1:]=["--v4","--stage3","--hud","--rounds","20","--output-dir",str(rt.root/"series")]
    try:
        play(global_runtime=rt)
    finally:
        rt.close()
        pygame.quit()

if __name__=="__main__":
    main()
