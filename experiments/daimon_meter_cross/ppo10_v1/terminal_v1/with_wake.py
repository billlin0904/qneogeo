from nash_live import Live as Original, MOBILE
from far_wake import FarWake, ARMS, WEIGHTS, face

class Live(Original):
    """Give the Iori fixture the existing long-distance wake game after knockdown."""
    def _pad(self,e,decide):
        _,d,p,g,y,h,k=e.hist[-1]
        b=self.bot
        if (e.p.character==27 and e.d.character==2 and d in MOBILE and 0<min(h,k)<=max(h,k)<=103
            and not (self.route or self.string or self.reply.active or self.jump_jab or self.head_chain
                     or self.close_chain or self.stock.ex or self.super_keys or self.far or self.queue
                     or self.cover or self.wait or self.gc_wait or b.lock or b.age is not None
                     or (b.action=='tenchi' and b.pending))):
            if p in (307,309,313,315,327,328) and g>50:
                self.wake=0
                return self.chase(e,g,d,face(e.p,e.d))
            if p==72 and e.hist[-2][2]!=72 and g>86:
                arm=self.rng.choices(ARMS,weights=WEIGHTS)[0]
                self.far=FarWake(arm,face(e.p,e.d))
                self.events.append('far_pick_'+arm)
                self.action='far_'+arm
                b.pending=[]
        return super()._pad(e,decide)
