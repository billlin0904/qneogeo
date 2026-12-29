"""Pursuit after normal landing. Never time a move using a predicted wake instant."""
from common import base as b, state, r, v
from ordinary_trial import LANDED, GROUND, WAKE, FALL, BLOCK, IDLE, Opponent
from collections import deque
from types import SimpleNamespace
from dataclasses import replace
OPTIONS=('low','hop_c','throw','bait','hop_d','empty_low','yuri','early_throw')
JUMPS={'hop_c':(122,13,12),'hop_d':(123,15,13),'yuri':(183,23,19)}
def branch(x,mode,reply,cache=False,debug=False):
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
    s=int(x['seat'])-1
    p,q=v.restore(state(x),x['hit_ram'],s)
    assert p.animation==131 and r.c.ram()[0x84e2-512*s]==0
    ref=mode=='reference'
    wake=v.Wake(98,r.c.ram,SimpleNamespace(observe=lambda *a:None))
    wake.last_damage=(-1,131)
    kyo=Opponent(reply)
    rt=b.Route()
    rt.spaced_low=True
    punish=b.Follow(26,1)
    history=deque(maxlen=40)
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
        if ref:
            key=wake.pad(t,p,q,False)
            pad=key if key is not None else (0 if press is None else block)
            if press is None and pad&771:
                start=t
                launch='crouchB' if pad&256 else 'standC' if pad&2 else None
        elif start is None:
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
        if not ref and 51<=q.animation<=56 and roll is None and age>=0:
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
        if not ref and (punish.blocked or p.routine in BLOCK and q.animation in (128,129,130,131)):
            pad=punish.pad(t,p,q)
            direction=None
        if direction is not None:
            checks+=1
            if pad&192!=direction:errors.append([age,pad,direction])
        if pad&771:inputs+=1
        if debug and age>=-4:print(age,p.animation,q.animation,p.x,q.x,pad,p.hp,q.hp)
        (a,z),ram=v.step(s,pad,kyo.pad(p,q,age))
        a=replace(a,hp=r.hp(a,ram,s))
        z=replace(z,hp=r.hp(z,ram,1-s))
        if s:
            ram=bytearray(ram)
            ram[0x8100:0x8300],ram[0x8300:0x8500]=ram[0x8300:0x8500],ram[0x8100:0x8300]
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
        if ref:wake.observe(t,(p,q),(a,z),rt)
        if punish.press is not None:punish.route.observe(t,punish.press,'standC',(p,q),(a,z),ram)
        history.append(b.frame_data((a,z),ram,b.relative(pad,p,q)))
        terminal=min(a.hp,z.hp)==0 or ram[0xa83a]==ram[0xa83b]==0
        knock=a.animation==150 and z.hp<q.hp and z.routine not in BLOCK
        stable=stable+1 if age>=45 and a.animation in IDLE and z.animation in IDLE and combo is None else 0
        p,q=a,z
        if terminal or knock or stable>=6 or age>=460:break
    assert rise is not None and (terminal or len(history)==40),(x['hit_ram'],reply,mode)
    ctx=dict(history=list(history),new_knockdown=knock,after_throw=bool(knock and grab is not None))
    outcome=(float(a.hp>z.hp)+.5*int(a.hp==z.hp)) if terminal else None
    key=b.save_handoff(ctx) if cache and not terminal else None
    rel=lambda t:None if t is None else t-rise
    expected=dict(low=97,hop_c=122,hop_d=123,yuri=183,empty_low=97).get(mode,97)
    executed=(grab is not None if isthrow else start is not None if mode=='bait' else
              first_act==expected and (mode!='yuri' or crossed))
    return dict(family=x['family'],hit_ram=x['hit_ram'],seat=s+1,mode=mode,reply=reply,
        rise=rise,observed=seen,start=rel(start),first_act=first_act,roll=rel(roll),catch=rel(catch),
        end=age+1,hp=[a.hp,z.hp],dealt=h0[1]-z.hp,taken=h0[0]-a.hp,events=events,
        heading_checks=checks,heading_errors=errors,executed=executed,direct=direct,rush=rush,crossed=crossed,
        entry=entry,buttons=inputs,handoff=key,terminal=outcome,
        reason='terminal' if terminal else 'knockdown' if knock else 'neutral' if stable>=6 else 'limit')
