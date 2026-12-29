"""Post-block inputs. Shared by the practice grid and the live controller."""
from moves import orient, word, signed, mask

ROWS = ('hold_high','hold_low','switch_low','roll_out','roll_in','check_rush')
COLS = ('high','low','air','rush','wait','special')
LABELS = dict(hold_high='後退站防',hold_low='蹲防轉對空',switch_low='先站後蹲',
              roll_in='前 AB 轉防守',roll_out='後 AB 轉防守',check_rush='守轉下 A 攔衝')
FREE_ACT = {0,1,2,21,22,23,24,45,46,47}
HOLD = 52
DURATION = 115


def contact(m):
    _,_,x,y,_,hits,_,stop,_ = m.sample()
    b=m.them
    return (x in (98,99,106,169) and not hits and 26<=y<=38
            and 0<stop<128 and 0<m.r[b+0x125]<128 and m.r[b+0xe2]&96==32)


def zone(gap):
    return 'recover-close' if gap<=55 else 'recover-space'


def threat(m):
    y=word(m.r,m.them+114)
    if 48<=y<=53:
        return None
    if 3<=y<=19 or (m.r[m.them+0x1d7] and signed(m.r,m.them+38)<signed(m.r,m.me+38)-6) or y in (120,121,122,123,124):
        return 'air'
    if 45<=y<=47:
        return 'rush'
    if y in (88,89,97,106,115,116):
        return 'low'
    if 128<=y<=225:
        return 'special'
    if 80<=y<128:
        return 'high'
    return None


class Cover:
    def __init__(self, name):
        self.name=name
        self.t=0
        self.free=None
        self.cancelled=False
        self.response=None
        self.check=None
        self.seen=0
        self.saw_guard=False

    def read(self,m):
        y=word(m.r,m.them+114)
        if 26<=y<=38:
            self.saw_guard=True
        if y in FREE_ACT or (self.t>50 and y in (29,30,31,35,36,37)):
            self.seen+=1
        if not self.response:
            self.response=threat(m)
        if not self.response and self.t>=84 and self.seen>=10:
            self.response='wait'

    def next(self,m):
        r=m.r
        x=word(r,m.me+114)
        if self.free is None and x in FREE_ACT and not 0<r[m.me+0x125]<128:
            self.free=self.t
        age=-1 if self.free is None else self.t-self.free
        danger=threat(m)
        if self.t>=DURATION or (age>=HOLD and not danger):
            return None
        self.t+=1
        # Maintain guard through locked frames. Releasing down during the
        # impact can change the CPU's response before we can even act.
        if age<0:
            return orient(m,64 if danger=='air' else 96)
        if self.name=='check_rush':
            if (self.check is None and x in FREE_ACT and danger=='rush'
                    and 28<=m.gap()<=76 and not 0<r[m.me+0x125]<128):
                self.check=age
            if self.check is not None and age-self.check<3:
                return mask('2A')
        if 0<=age<3 and self.name in ('roll_in','roll_out'):
            return orient(m,mask('6AB' if self.name=='roll_in' else '4AB'))
        if self.name=='retry_c' and 0<=age<6:
            return mask('C')
        high=(danger=='air' or (danger!='low' and
              (self.name=='hold_high' or (self.name=='switch_low' and age<16))))
        return orient(m,64 if high else 96)
