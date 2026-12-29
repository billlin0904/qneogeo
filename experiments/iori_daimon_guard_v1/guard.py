"""A per-round postprocessor for Iori. Takes two current Fighter observations and
Iori's proposed pad only. No opponent input, RNG, or read-ahead."""
from iori_anti_air import AntiAirOniyaki
from fbneo_rollouts import guard

READY=AntiAirOniyaki.ready_routines
BLOCK=(0x1d130,0x1d154)
UP,C,DOWN=16,2,32

class Guard:
    def __init__(self):
        self.reset()
    def reset(self):
        self.wait=0
        self.hop=None
        self.note=''
    def process(self,d,i,pad):
        self.note=''
        if d.character!=2 or i.character!=27 or i.hp>=128 or d.hp>=128:
            self.reset()
            return pad
        gap=abs(d.x-i.x)
        back=guard(i,d)&~DOWN
        free=i.routine in READY and i.hitstop<=0
        # Record real block contact, never an animation alone.
        if d.animation==123 and i.routine in BLOCK and (i.contact_flags&96)==32:
            self.wait=24
            self.hop=None
            self.note='blocked_jd'
            return pad
        if i.animation>=250:
            self.reset()
            return pad
        if self.hop is not None:
            t=self.hop
            self.hop+=1
            if t<4:
                self.note='hop_back'
                return UP|back
            if t<14 and 3<=i.animation<=19:
                self.note='air_C' if t>=11 else 'air_wait'
                return C if t>=11 else 0
            if t<14 and i.animation==122:
                self.note='air_C'
                return C
            self.hop=None
        if self.wait:
            self.wait-=1
            if free:
                # Only the first actionable frame. If Daimon has taken off again
                # or started a low, do not jump away from a non-throw.
                self.wait=0
                if gap<=86 and abs(i.y-d.y)<=5 and d.animation==1 and d.routine==0x14258:
                    self.hop=1
                    self.note='evade'
                    return UP|back
        if (d.animation==123 and d.routine==0x14704 and gap<=105 and
                free and pad in (96,160)):
            self.note='stand_jd'
            return back
        return pad
