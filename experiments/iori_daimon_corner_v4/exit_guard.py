"""A local extension to v3 for Iori after a confirmed roll through Daimon."""
from corner_ab import CornerAB
from escapes import Escape, defense
from guard import READY, UP

class Exit(Escape):
    def at_exit(self,d,i):
        return (self.roll and self.t-self.roll==(31 if self.jd else 29)
                and i.animation==(59 if self.jd else 53)
                and (i.x<d.x)==(self.fwd==64) and i.x!=d.x
                and (d.character,i.character)==(2,27) and 0<=i.hp==self.hp<=103
                and 0<=d.hp<=103 and max(i.hitstop,d.hitstop)<=0
                and abs(i.y-d.y)<=3)

    walking=0
    recovery=0

    def tick(self,d,i,stock,combo):
        self.recovery=self.recovery+1 if d.animation==129 else 0
        key=super().tick(d,i,stock,combo)
        # Walking into C has a few neutral frames before ACT 98. Keep the
        # stick neutral here so the base policy cannot turn it into a 2C.
        if (key is None and self.walking and self.press and 0<self.t-self.press<=5
                and not self.follow.hits and not self.follow.aborted
                and i.hp==self.hp and i.animation in (0,1) and d.animation==129):
            self.note='ab_confirm'
            return 0
        if key is not None or self.press:
            return key
        gap=abs(i.x-d.x)
        if not self.walking:
            # The tip of close C can reach a recovering Daimon at 58,
            # but 6A whiffs after pushback. Step in only on a fresh ACT 129.
            if not (self.jd and self.at_exit(d,i) and 47<gap<=58 and 0<self.recovery<=5):
                return None
        if (d.animation!=129 or self.walking>=14 or (i.x<d.x)!=(self.fwd==64)
                or not 0<gap<=58 or i.hp!=self.hp or not 0<=d.hp<=103
                or abs(i.y-d.y)>3 or max(i.hitstop,d.hitstop)>0
                or i.animation not in (59,0,1,2,21,22,23,29,30,31,35,36,37)):
            return None
        if gap>46:
            self.walking+=1
            self.note='ab_step'
            return self.fwd^192
        self.press=self.t
        self.prev=i,d
        self.note='ab_punish'
        return 2

class ExitGuard(CornerAB):
    def __init__(self,seed,emit=None,table=None):
        super().__init__(seed,emit,table)
        self.caution=0

    def select_ab(self,ctx,d,i):
        super().select_ab(ctx,d,i)
        self.escape=Exit(ctx,self.escape.name,d,i)
        self.caution=0

    def process(self,d,i,pad,stock,combo):
        before=self.escape
        key=super().process(d,i,pad,stock,combo)
        self.caution=max(0,self.caution-1)
        if (d.character,i.character)!=(2,27) or not (0<=i.hp<=103 and 0<=d.hp<=103):
            self.caution=0
            return key
        if before and not before.press and self.escape is None and (before.at_exit(d,i) or before.walking):
            self.caution=52
        if self.caution:
            gap=abs(i.x-d.x)
            if (i.animation>=250 or d.animation>=250 or gap>110
                    or self.play or self.hop is not None or self.lock or self.escape):
                self.caution=0
            # Only suppress an unprotected, discretionary jump. Explicit throw
            # evasion, committed moves, anti-air and confirmed routes take priority.
            elif (not self.note and key&UP and i.routine in READY and i.hitstop<=0
                    and abs(d.y-i.y)<=4 and 43<=gap<=90
                    and d.animation in (0,1,2,21,22,23,129,209)):
                self.note='ab_stay'
                return defense(d,i)
        return key
