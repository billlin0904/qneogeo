from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
import play20 as p
from iori_live_v4_player import p2ram
import common as c
c.setup()
x=next(x for x in c.panel('check') if int(x['seat'])==2)
for arm in ('normal','ab'):
    for choice in c.options(arm):
        trace=[]
        raw=c.v.step
        def track(seat,pad,defend):
            post,ram=raw(seat,pad,defend)
            trace.append((pad,[replace(a,hp=c.r.hp(a,ram,1-i)) for i,a in enumerate(post)],p2ram(ram)))
            return post,ram
        start=c.v.restore(c.state(x),x['hit_ram'],1)
        view=p2ram(c.r.c.ram())
        with patch.object(c.v,'step',track):
            record=c.get_module(arm).branch(x,choice,'back_roll')
        log=[]
        rt=SimpleNamespace(brains={arm:p.Memory(arm)})
        rt.brains[arm].choose=lambda r:(choice,{})
        session=SimpleNamespace(log=lambda evt,**kw:log.append((evt,kw)),observe=lambda *a:None)
        wake=p.OrdinaryWake(98,lambda:view,session,rt)
        wake.pending_v3=0
        diff=[]
        for t,(expected,post,ram) in enumerate(trace):
            key=wake.trial_pad(t,*start)
            if key!=expected:diff.append((t,key,expected))
            view=ram
            wake.observe(t,start,post,p.JumpCloseRoute())
            start=post
        print(arm,choice,len(trace),len(diff),diff[:1],log[-1][0])
        assert not diff and log[-1][0]=='ordinary_v3_result'
