from quake_timing import align
from pathlib import Path
import sys,random
sys.path.insert(0,'F:/Source/KOF98-Vision-Lab/training/daimon/neutral_ab')
from roll import *
from routes import masks
JUMP=masks('jump_hell')
CLOUD=command('cloud','A',1)
MOBILE=(0,1,2,21,22,23,46,47)

from belief import Belief, ACTIONS, OMEGA_AT
from far_wake import FarWake,ARMS,WEIGHTS
from corner_heads import CornerHeads
from close_confirm import CloseConfirm
from arsenal import String
from post_guard_confirm import BlockReply
from clark_confirm import JumpJab, jump_reply
from omega_defense import OmegaDefense
from wall_game import WallGame,WallBelief,ARMS as WALL_ARMS
from mid_oki import MidGame,MidBelief
from throw_guard import GRAPPLERS, ThrowGuard
class Live(Roll):
    def __init__(self,net,seed=98,belief=None):
        self.belief=belief or Belief()
        self.tracking=0
        super().__init__(net)
        from yamazaki_game import DEFENSE
        self.bot.defense_table=DEFENSE
        self.rng=random.Random(seed)
        self.wall_rng=random.Random(seed+3600)
        if not hasattr(self.belief,'walls'):self.belief.walls=(WallBelief(),WallBelief(True))
        self.belief.wall=self.belief.walls[0]
        if not hasattr(self.belief,'mid'):self.belief.mid=MidBelief()
        self.mid=MidGame(self.belief.mid)
        self.wall=WallGame(self.belief.wall)
        self.anti_grab=ThrowGuard()
        self.clark=None
        self.clark_seed=seed
        self.frame=self.cd=self.brake=self.wake=0
        self.route=self.mix=None
        self.events=[]
        self.far=None
        self.enable_far=True
        self.reply=BlockReply()
        self.jump_jab=None
        self.omega=OmegaDefense()
        self.head_chain=None
        self.max_cd=0
        self.string=None
        self.super_keys=[];self.super_cd=0
        from stock_game import Stock
        self.stock=Stock(self.belief,seed)
        self.string_cd=5
        self.combo_rng=random.Random(seed+309)
        self.close_chain=None
    def meter_opening(self,e):
        """Only observed positions/ACT. Reserve the wall for the two payoff tables."""
        _,d,p,g,y,h,k=e.hist[-1]
        b=self.bot
        if (not 1<=e.r[0x84e2]<=5 or self.super_cd or self.route or self.string
                or self.head_chain or self.close_chain or self.wall.observing
                or self.omega.keys or self.reply.active or b.lock or b.age is not None
                or self.gc_wait or self.tracking or not 0<min(h,k)<=max(h,k)<=103
                or h<e.hist[-2][-2] or abs(y)>4):
            return
        # Buffer during block recovery only on the close landing transition.
        if d==29 and p==10 and e.hist[-2][2]!=10 and g<=34:
            return 'land_hell'
        if self.cover or self.watch or self.queue or self.wait:return
        if (p==72 and 11<=self.wake<=14 and d in (*MOBILE,45) and g<=61
                and min(e.p.x,768-e.p.x)>34 and not self.mix):
            return 'mid_game'
        if p==54 and d in (0,1,2,21,22,23) and g<=40 and e.hist[-2][1]==47:
            return 'roll_hell'

    def super_step(self,e):
        _,d,p,g,y,h,k=e.hist[-1]
        if (d>=250 or 70<=d<80 or h<e.hist[-2][-2] or min(h,k)<=0
                or max(h,k)>103 or face(e.p,e.d)!=self.super_face):
            self.super_keys.clear()
            return None
        self.action=self.super_reason
        return self.super_keys.pop(0)


    def combo(self,name,e):
        self.bot.pending=[]
        self.bot.age=None
        if name in ('close_tenchi','jab_tenchi') and 1<=e.r[0x84e2]<=5:
            name=name.replace('tenchi','hell')
        self.string=String(name,face(e.p,e.d))
        self.string_cd=95
        self.events.append(name)
        self.action=name
        return self.string.step(e)

    def begin(self,name,s):
        self.route=name
        self.sign=s
        self.frame=0
        self.bot.pending=[]
        self.events.append(name)
        if name.startswith('wake_'):self.tracking=1
    def step_route(self,e):
        self.frame+=1
        f=self.frame
        _,d,p,g,y,dh,ph=e.hist[-1]
        if d>=250 or 70<=d<80 or capture(e) or min(dh,ph)<=0 or max(dh,ph)>103:
            self.route=None
            return None
        if self.route=='jump_hell':
            # Only commit when the previous hit actually damaged Kyo.
            if f==1:self.before=ph
            if f in (43,54,74):
                expect={43:123,54:107,74:209}[f]
                confirmed=any(z[1]==expect and z[-1]<self.before for z in list(e.hist)[-15:])
                if not confirmed or (f==74 and not 1<=e.r[0x84e2]<=5):
                    self.route=None
                    self.action='combo_stop'
                    return orient(96,face(e.p,e.d))
                self.before=ph
            if f<=78:
                self.action='jump_hell'
                return orient(JUMP.get(f,0),self.sign)
        else:
            seq=CLOUD if self.route=='cloud' else command('tenchi','C',1) if self.route=='wake_throw' else [2]*4
            if f<=len(seq):
                self.action=self.route
                return orient(seq[f-1],self.sign)
        self.route=None
        return None
    def observe_wake(self,e):
        if not self.tracking:return
        _,d,p,g,dy,dh,ph=e.hist[-1]
        self.tracking+=1
        result=None
        if p in (3,7,11,4,8,12,15,17):result='jump'
        elif p in (80,81):result='jab'
        elif p in (30,36) or capture(e):result='hold'
        elif self.tracking>27 or p>=250 or d>=250 or p in range(51,60):result='other'
        if result:
            self.belief.see(result)
            self.tracking=0
    def chase(self,e,g,d,s):
        # Only after confirmed knockdown. Buffer 66, sustain the run through
        # wake-up, then allow for skid before the original strike/throw window.
        self.bot.pending=[]
        if g<=40 or (d in (45,46) and g<=54):
            self.action='wake_wait'
            return 0
        self.action='wake_close'
        if d not in (45,46,47) and g>62:
            recent=[z[0]&128 for z in list(e.hist)[-3:]]
            if recent[-1] and (recent[-2] or not recent[-3]):
                return 0
        return orient(128,s)

    def pad(self,e,decide):
        align(self, e)
        # Delay only a new neutral PPO throw. Recheck before each extra step.
        if e.p.character!=36 or e.d.character!=2:
            self.pursuit=None
            return self._pad(e,decide)
        _,d,p,g,y,h,k=e.hist[-1]
        b=self.bot
        s=face(e.p,e.d)
        track=getattr(self,'pursuit',None)
        self.pursuit=None
        if track and b.action=='tenchi' and b.pending:
            kind,remaining,direction=track
            if (s!=direction or d not in MOBILE or p not in (0,1,2,21,22,23,72,79)
                    or abs(y)>4 or not 0<min(h,k) or max(h,k)>103):
                b.pending=[]
            elif remaining and ((kind=='wake' and p==72 and self.wake<17)
                                 or (kind=='retreat' and p==2 and g>63)):
                b.pending.insert(0,orient(128,s))
                self.pursuit=(kind,remaining-1,s)
        picked=False
        def choose():
            nonlocal picked
            a=decide()
            picked=a==4
            return a
        key=self._pad(e,choose)
        if self.action!='tenchi':
            self.pursuit=None
        elif picked and d==46 and 0<min(h,k) and max(h,k)<=103:
            # Tenchi takes 11 frames before C. Start buffering during wake-up.
            if p==72 and self.wake<18:
                self.pursuit=('wake',16,s)
            # Project retreat up to the wall, minus our run/skid displacement before C.
            elif p==2 and g>63 and g+min(27,max(0,min(e.p.x,768-e.p.x)-34))-20>74:
                self.pursuit=('retreat',8,s)
            if self.pursuit:
                b.pending.insert(0,key)
        if self.pursuit:
            self.action='track_'+self.pursuit[0]
        return key

    def _pad(self,e,decide):
        if e.p.character in (0,36) and self.belief.character!=e.p.character:
            self.belief=Belief(e.p.character)
            self.tracking=0
            self.mix=None
        self.observe_wake(e)
        _,d,p,g,y,dh,ph=e.hist[-1]
        b=self.bot;s=face(e.p,e.d)
        self.cd=max(0,self.cd-1)
        self.brake=max(0,self.brake-1)
        self.wake=self.wake+1 if p==72 else 0
        if not self.wake:
            self.mix=None
            self.far_started=False
        self.max_cd=max(0,self.max_cd-1)
        self.string_cd=max(0,self.string_cd-1)
        if e.d.character==2:
            key=jump_reply(self,e)
            if key is not None:return key
            opening=self.reply.observe(e)
            if (opening and not self.reply.active and not self.route and not self.string
                    and not self.head_chain and not self.close_chain and not self.super_keys
                    and not self.cover and not self.gc_wait and not self.queue and not self.wait
                    and not self.stock.ex and not self.mid.exchange and not self.wall.exchange
                    and not b.lock and b.age is None and not (b.action=='tenchi' and b.pending)):
                self.reply.start(e)
                self.watch=None
                b.pending=[]
                self.events.append('block_2a')
            if self.reply.active:
                key=self.reply.step(e)
                if key is not None:
                    self.action=self.reply.label
                    if self.reply.t==12:self.events.append(self.action)
                    return key
            key=self.stock.step(self,e)
            if key is not None:return key
            if self.super_keys and self.super_reason=='meter_hell':
                key=self.super_step(e)
                if key is not None:return key
        if e.p.character==7 and e.d.character==2:
            from robert_guard import respond
            key=respond(self,e)
            if key is not None:return key
        if e.p.character==14 and e.d.character==2:
            from chin_guard import respond
            key=respond(self,e)
            if key is not None:return key
        if e.p.character==15 and e.d.character==2:
            from chizuru_guard import defend
            key=defend(self,e)
            if key is not None:return key
        if e.p.character==24 and e.d.character==2:
            if not hasattr(self,'yam'):
                from yamazaki_game import Match
                self.yam=Match(self)
            key=self.yam.step(self,e)
            if key is not None:return key
        if e.p.character==20 and e.d.character==2:
            if not hasattr(self,'choi'):
                from choi_game import Choi
                self.choi=Choi(self.belief,self.clark_seed)
            key=self.choi.play(e,self)
            if key is not None:return key
        if e.p.character==9 and e.d.character==2:
            if not hasattr(self,'leona'):
                from leona_game import Leona
                self.leona=Leona(self.belief,self.clark_seed)
            key=self.leona.play(e,self)
            if key is not None:return key
        if e.p.character==11 and e.d.character==2:
            if self.clark is None:
                from clark_game import ClarkGame
                self.clark=ClarkGame(self.belief,self.clark_seed)
            key=self.clark.play(e,self)
            if key is not None:return key
        if e.p.character==36 and e.d.character==2:
            # Keep the posterior pinned to the stock at sampling, even after spending it.
            if not self.wall.observing and not self.wall.exchange:
                self.wall.b=self.belief.wall=self.belief.walls[int(1<=e.r[0x84e2]<=5)]
            self.mid.observe(e)
            if self.mid.exchange:
                pad=self.mid.step(e,self)
                if pad is not None:return pad
            self.wall.observe(e)
            if self.wall.exchange:
                pad=self.wall.step(e,self)
                if pad is not None:return pad
        if getattr(self,'far',None):
            x=self.far.step(e)
            if x is not None:return x
            self.far=None
        if e.p.character==36:
            self.super_cd=max(0,self.super_cd-1)
            if self.super_keys:
                x=self.super_step(e)
                if x is not None:return x
            reason=self.meter_opening(e)
            if reason=='mid_game':
                return self.mid.start(self,e)
            if reason:
                self.super_reason=reason
                self.super_face=s
                self.super_cd=70
                self.super_keys=list(command('hell','C',s))
                self.pursuit=None
                b.pending=[]
                self.events.append(reason)
                return self.super_step(e)
            answer=self.omega.step(e,self)
            if answer is not None:
                self.action=self.omega.label
                return answer
        # Airborne opponents can reach the wall after the first hit.
        wall_launch = min(e.p.x,768-e.p.x) <= (34 if e.p.character==0 else 64)
        # Also chain from a mid-stage PPO anti-air that already landed.
        if (not self.string and not self.head_chain and not self.close_chain and not self.route
                and not b.lock and not self.cover and d==209 and not wall_launch
                and 0<ph<e.hist[-2][-1] and dh==e.hist[-2][-2]
                and e.d.character==2 and -55<=y<0 and g<=68 and p<250):
            b.age=None
            return self.combo('mid_head',e)
        if self.string:
            x=self.string.step(e)
            if x is not None:
                self.action=self.string.label
                return x
            self.string=None
        # Confirm a grounded normal outside a committed string. Contact was on
        # tick 10 in the Omega fixtures. Preserve airborne 3C follow-ups.
        powered=e.d.character==2 and 1<=e.r[0x84e2]<=5
        if (powered and not self.close_chain and not self.head_chain and not self.route
                and not b.lock and not self.cover and not self.wait and not self.queue
                and d in (80,98) and abs(y)<=2 and g<=46 and 0<ph<e.hist[-2][-1]<=103
                and 0<dh==e.hist[-2][-2]<=103 and p not in range(26,40)):
            b.pending=[]; b.age=None
            self.watch=None; self.gc_wait=0
            name='jab_hell' if d==80 else 'close_hell'
            self.string=String(name,s)
            self.string.age=10
            self.string.connected=True
            self.action=name
            self.events.append(name)
            return self.string.step(e)
        # 對手實際扣血且仍在地面才接 41236C。格擋、跳躍、相殺和 KO 不追。
        if (not self.close_chain and not self.head_chain and not self.route
                and not b.lock and not self.cover and not self.wait and not self.queue
                and e.d.character==2 and d==98 and abs(y)<=2
                and g<=66 and 0<ph<e.hist[-2][-1]<=103 and 0<dh==e.hist[-2][-2]<=103
                and p not in (29,30,31,35,36,37)):
            b.pending=[]
            b.age=None
            self.watch=None
            self.gc_wait=0
            self.close_chain=CloseConfirm(e)
            self.events.append('close_stump')
        if self.close_chain:
            x=self.close_chain.step(e)
            if x is not None:
                self.action=self.close_chain.action
                return x
            self.close_chain=None
        # Adopt a confirmed airborne 3C from the existing anti-air controller too.
        if (not self.head_chain and not self.route and not b.lock and not self.cover
                and d==209 and -55<=y<0 and ph<e.hist[-2][-1] and dh==e.hist[-2][-2]
                and p<250 and g<=(65 if e.p.character==0 else 80) and wall_launch
                and e.d.character==2 and not self.close_chain):
            b.age=None
            b.pending=[]
            self.head_chain=CornerHeads()
        if self.head_chain:
            x=self.head_chain.step(e)
            if x is not None:
                self.action=self.head_chain.label
                return x
            self.head_chain=None
        if self.route:
            x=self.step_route(e)
            if x is not None:return x
        # Terry rushes into throw range before the 11-frame Tenchi input
        # completes. Intercept on approach, before ACT 424 locks our inputs.
        if e.p.character==3 and e.d.character==2:
            self.terry_cd=max(0,getattr(self,'terry_cd',0)-1)
            if d in (30,31) and g<=43 and p in (0,1,2):
                self.action='terry_guard_release'
                return orient(66,s)  # back + C
            if (not self.terry_cd and not self.route and not self.queue and not self.wait
                    and not b.lock and b.age is None and not self.cover and not self.gc_wait
                    and d in (0,1,2,21,22,23,45,46,47) and abs(y)<=3
                    and p in (0,1,2,21,22,23,45,46,47,53,72)
                    and g<=(96 if p==46 else 84 if p==1 else 70)):
                b.pending=[]
                if p==72 and self.wake<18:
                    self.action='terry_spacing'
                    return orient(96,s)
                self.terry_cd=12
                self.action='terry_check'
                return orient(162,s)  # down-forward + C
        if e.d.character==2 and e.p.character in GRAPPLERS and getattr(self,'enable_grapple',True):
            key=self.anti_grab.step(self,e)
            if key is not None:return key
        free=(not self.cover and not self.watch and not self.gc_wait and not b.lock and b.age is None
              and not self.wait and not self.queue and not (b.action=='tenchi' and b.pending and len(b.pending)<6)
              and 0<min(dh,ph) and max(dh,ph)<=103 and e.d.character==2 and (d in MOBILE or (d==45 and p in (286,293,307,309,313,328,72))))
        if e.p.character==36 and d==45 and p==72 and not (b.lock or self.cover or self.watch or self.gc_wait or self.queue or self.wait or b.age is not None) and 0<min(dh,ph)<=max(dh,ph)<=103:
            free=True
        corner=e.p.x<=34 or e.p.x>=734
        if free:
            # Omega wakes faster than Kyo. Reserve both options until the
            # shared distance check; never sample a throw-only distant state.
            if e.p.character==36 and self.wake and self.wake<=18:
                if self.wake<14 and g<=120:
                    return self.chase(e,g,d,s)
                if self.wake==14 and g<=56:
                    if min(e.p.x,768-e.p.x)<=34:
                        arm=self.wall_rng.choices(self.wall.b.arms,weights=self.wall.b.pi,k=1)[0]
                        self.events.append('sample_'+arm)
                        b.pending=[]
                        self.pursuit=None
                        self.wall.begin(arm)
                        return self.wall.step(e,self)
                    self.mix=self.rng.choices(ACTIONS,weights=self.belief.pi,k=1)[0]
                    self.events.append('sample_'+self.mix)
                if self.mix:
                    b.pending=[]
                    if self.wake<OMEGA_AT[self.mix]:
                        self.action='wake_wait'
                        return 0
                    if self.wake==OMEGA_AT[self.mix]:
                        self.begin(self.mix,s)
                        self.mix=None
                        return self.step_route(e)
                    self.mix=None
            if (corner and 30<=g<=65 and p==3 and e.hist[-2][2]!=3
                    and d in (0,1,2,21,22,23) and e.d.character==2):
                b.pending=[]
                self.head_chain=CornerHeads()
                self.action='corner_head1'
                return self.head_chain.step(e)
            if (not corner and 32<=g<=65 and p==3 and e.hist[-2][2]!=3
                    and d in (0,1,2,21,22,23) and e.d.character==2):
                return self.combo('mid_head',e)
            if e.p.character==0 and getattr(self,'enable_far',True) and self.wake==1 and g>=160 and e.d.character==2:
                b.pending=[]
                arm=self.rng.choices(ARMS,weights=WEIGHTS,k=1)[0]
                self.far_started=True
                self.far=FarWake(arm,s)
                self.action="far_"+arm
                self.events.append(self.action)
                return self.far.step(e)
            if e.p.character==0 and p in (286,293,307,309,313,328):
                return self.chase(e,g,d,s)
            # ADV MAX consumes one stock. Never press ABC again while MAX is active.
            if ((e.p.character==0 or (e.p.character==36 and e.r[0x84e2]>=2 and g>=200)) and not self.max_cd and not b.pending and g>=155 and abs(y)<=2
                    and d in (0,1,2) and p in (0,1,2,21,23)
                    and 1<=e.r[0x84e2]<=5 and not e.r[0x84bb]):
                self.max_cd=90
                self.action='max_abc'
                self.events.append(self.action)
                return 259
            # A held forward continues ACT 46 even with no new dash decision.
            if e.p.character==0 and d==46 and p!=72 and p not in START and p not in (3,7,11) and (
                g<=78 or (p!=72 and all(z[1]==46 for z in list(e.hist)[-6:]))):
                b.pending=[]
                self.brake=18
                self.action='run_stop'
                return orient(96,s)
            if p in (3,7) and e.hist[-2][2]!=p and 32<=g<=84 and not (corner and g<=70) and not (
                # A buffered 6 before 41236A can resolve as a whiffed Tenchi (194).
                b.action=='tenchi' or d in (46,47) or any(z[0]&128 for z in list(e.hist)[-8:])
                or (p==7 and g<45)):
                self.begin('cloud',s)
            elif e.p.character==0 and self.wake and self.wake<=23 and not getattr(self,"far_started",False):
                if self.mix is None and self.wake<=17:
                    self.mix='wake_throw' if self.rng.random()<self.belief.pi[0] else 'wake_strike'
                if self.mix:
                    b.pending=[]
                    at=23 if self.mix=='wake_throw' else 18
                    if self.wake<at:
                        return self.chase(e,g,d,s)
                    if self.wake==at and g<=(60 if at==23 else 48):
                        self.begin(self.mix,s)
                    self.mix=None
            elif (powered and e.p.character==36 and not self.string_cd and not b.pending and not self.wake
                  and not self.tracking and not self.brake and g<=40 and abs(y)<=2
                  and d in (0,1,2,21,22,23) and p in (0,1,2,21,23)):
                name='storm' if p in (21,23) else 'close_hell' if g<=32 else 'jab_hell'
                return self.combo(name,e)
            elif (e.p.character not in GRAPPLERS and corner and 36<=g<=84 and not self.cd and 1<=e.r[0x84e2]<=5
                  and d in (0,1,2) and p in (0,1,2,21,23) and abs(y)<=2 and not b.pending):
                self.begin('jump_hell',s)
                self.cd=150
            if self.route:return self.step_route(e)
            # Leave wake-up Nash, committed throw inputs and defensive locks alone.
            if (not self.string_cd and not b.pending and not self.wake and not self.tracking
                    and d in (0,1,2,21,22,23) and p in (0,1,2,21,23) and abs(y)<=2
                    and e.d.character==2 and not self.brake):
                meter=1<=e.r[0x84e2]<=5
                if g<=46:
                    if meter:  # Both normal and MAX Storm are supported.
                        name='storm' if p in (21,23) or self.combo_rng.random()<.4 else 'jab_hell'
                    else:
                        name='jab_tenchi' if g>44 else self.combo_rng.choice(('close_tenchi','jab_tenchi'))
                    return self.combo(name,e)
                if e.p.character not in GRAPPLERS and 71<=g<=90 and not self.cd and self.combo_rng.random()<.2:
                    self.cd=150
                    if g>85:return self.combo('jump_stump',e)
                    self.jump_jab=JumpJab(s,release=2)
                    return jump_reply(self,e)
        def moderated():
            a=decide()
            if e.p.character==24 and a==3:
                return 2 if g>72 else 0
            if e.p.character==24 and a==4:
                # No blind full half-circle into rolls, knockdowns or active strikes.
                return 2 if g>62 and p in (0,1,2,21,22,23) else 0
            if e.p.character==11 and a==4 and (g>56 or p in (161,162,164) or p in range(26,40)):
                return 0 if g<=85 else 2
            if (e.p.character==11 and g<=84 and p in (0,1,161,162,164) and a in (2,3,4)
                    and self.anti_grab.cool):return 0
            if a==3 and (g<=95 or self.brake):
                return 0 if g<=56 else 2
            # Clark only: replace remaining PPO dash requests with crouch
            # guard. Preserve the walk/brake rule above and committed inputs.
            if e.d.character==2 and e.p.character==11 and a==3:
                self.events.append('hold_instead')
                return 0
            return a
        x=super().pad(e,moderated)
        if e.d.character==2:
            x=self.stock.upgrade(self,e,x)
        if free and e.p.character==0 and self.action in ('dash','walk') and g<=69 and p<80:
            b.pending=[]
            self.brake=12
            self.action='approach_brake'
            return orient(96,s)
        return x
























