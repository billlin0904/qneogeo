"""Daimon ground-throw cues after blocked 2B, roll and close pressure."""
from guard import Guard,READY,UP,C,DOWN,guard

class GroundGuard(Guard):
    def __init__(self):
        super().__init__()
        self.prev=None
        self.same=self.recent=self.cooldown=self.lock=0
        self.direction=0
    def cue(self,d,i):
        if (d.character,i.character)!=(2,27) or i.hp>=128 or d.hp>=128:
            self.__init__();return ''
        previous=self.prev
        self.prev=d.animation
        self.same=self.same+1 if previous==d.animation else 1
        self.cooldown=max(0,self.cooldown-1)
        self.recent=max(0,self.recent-1)
        if i.animation==97 and 26<=d.animation<=38:
            self.recent=20
        if self.cooldown or i.hitstop>0 or abs(d.y-i.y)>5 or self.hop is not None:return ''
        gap=abs(d.x-i.x)
        if i.routine not in READY:return ''
        if self.recent and gap<=88 and d.animation in (27,28,34,1):
            return 'jab_block'
        if d.animation==136 and self.same>=6 and gap<=78:return 'ukemi'
        if d.animation in (149,150,152) and gap<=82:return 'rush_grab'
        if previous==1 and d.animation==21 and gap<=80:return 'step_down'
        return ''
    def process(self,d,i,pad):
        cue=self.cue(d,i)
        if self.lock:
            self.note=''
            t=15-self.lock
            self.lock-=1
            if i.animation>=250 or i.hitstop>0:
                self.lock=0
                return pad
            if t<4:
                self.note='escape_up'
                return UP|self.direction
            if 3<=i.animation<=19 or i.animation==122:
                self.note='jump_C' if t>=11 else 'wait_C'
                return C if t>=11 else 0
            self.lock=0
        out=super().process(d,i,pad)
        if self.note=='evade':self.cooldown=32
        if self.note or not cue:return out
        self.wait=self.recent=0
        self.cooldown=32
        self.lock=14
        self.direction=self.aim(cue,d,i)
        self.note=cue
        return UP|self.direction
    def aim(self,cue,d,i):
        back=guard(i,d)&~DOWN
        if cue=='ukemi':return back^192
        if cue=='jab_block':return 0
        return back
