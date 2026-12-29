"""Range-aware C starters, separate from the v0.3+S checkpoint and tables."""
from strategy import INDEX, NAMES, signed, word
from seal_wake import SealDriver
from punish import ConfirmC


def starter(m, vote):
    """Choose a grounded normal before the strike. Never buffer 6A on a far C."""
    r,a,b=m.r,m.me,m.them
    if vote not in ('poke','quick') or r[b+112]>=38:
        return ''
    y=word(r,b+114)
    if (r[b+0x1d7] or abs(signed(r,a+38)-signed(r,b+38))>3
            or 3<=y<=19 or 26<=y<=38 or y>=250):
        return ''
    gap=m.gap()
    # The close matrix already owns quick at <=35. Keep the tested matrix rows.
    if vote=='quick' and 36<=gap<=46:
        return '5C'
    if vote=='poke' and (50<=gap<=72 or (73<=gap<=94 and y in (1,46,52,53))):
        return '2C'
    return ''


class ReachDriver(SealDriver):
    """Preserve the sampled policy label separately from the executed move."""
    def choose(self,i):
        choice=NAMES[i]
        self.c_starter='' if self.forced is not None or self.wake else starter(self.m,choice)
        if not self.c_starter:
            return super().choose(i)
        # Both alternatives are outside the corresponding matrix's rows.
        # Never credit the Bayesian memory with an unexecuted option.
        if self.ctx and choice in self.book.tables[self.ctx]['actions']:
            self.c_starter=''
            return super().choose(i)
        if self.c_starter=='5C':
            return super().choose(INDEX['poke'])
        # Let the driver reset timers, then route the first physical input and
        # the subsequent 106 -> 212 -> 142 hit checks through ConfirmC.
        super().choose(i)
        self.current=ConfirmC(self.m,crouch=True)
        self.name=self.current.name
        self.events.append('reach_2C')
        return self.current.next(self.m)

    def tick(self,key):
        m=self.m
        if self.name!='throw' or self.frames-self.last_choice>=11:
            return super().tick(key)
        before=m.sample()
        done=super().tick(key)
        h,p,x,y,_,hits,*_=m.sample()
        # A failed 6C throw can produce a real close C. Switch only when
        # the engine reports that strike, not a throw, chip, or airborne hit.
        if (done or x!=98 or hits!=1 or h!=before[0] or p>=before[1]
                or m.r[m.them+112]>=38 or m.r[m.them+0x1d7]
                or abs(signed(m.r,m.me+38)-signed(m.r,m.them+38))>3
                or 26<=y<=38):
            return done
        opt=ConfirmC(m)
        # Normal close C connects at tick 8. Re-enter after that hit so
        # the existing hit check and second-hit gate also protect this route.
        opt.t=8
        opt.hits=[(98,1)]
        self.current=opt
        self.name='poke'
        self.chain=[(98,1)]
        self.events.append('throw_became_close_c')
        return done
