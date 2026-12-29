"""Shared physical inputs for both the matrix and the live corner response."""
from guard import guard
A,B,C,D=1,256,2,512
ROWS=['backC','fastC','hopD','upC','jab','lowB','closeC','guard','read']
HOPS=['backC','smartC','lateD','upLate']
COLS=['head','throw','low','feint','cloud','bait']
def wall(d,i):
    return (i.x>=688 and d.x<i.x) or (i.x<=80 and d.x>i.x)
def context(cue,gap):
    return ('jd' if cue=='evade' else 'step')+('_close' if gap<=50 else '_reach')

def keys(name,back):
    fw=back^192
    if name in ('backC','fastC','hopD','upC'):
        delay=11 if name=='backC' else 5
        return [(0 if name=='upC' else back)|16]*4+[0]*(delay-4)+[D if name=='hopD' else C]*(14-delay)
    if name in ('smartC','lateD','upLate'):
        return [(0 if name=='upLate' else back)|16]*4+[0]*7+[D if name=='lateD' else C]*3
    if name=='guard':return [back|32]*14
    if name=='read':return [back|32]*18
    if name=='jab':return [32|A]*3
    if name=='lowB':return [32|B]*3
    if name=='closeC':return [C]*3
    raise KeyError(name)
def abort(i,t):
    return t and (i.animation>=250 or i.hitstop>0 or i.hp>=128 or 70<=i.animation<80)

class Action:
    def __init__(self,name,back):
        self.name=name
        self.back=back
        self.t=0
        self.seq=keys(name,back)
        self.down=False
        self.converted=False
    def tick(self,d,i):
        if abort(i,self.t):return None
        if self.name=='smartC' and self.t==5 and d.animation not in (21,22,23,129):
            self.seq=keys('fastC',self.back)
        if self.name=='read' and not self.converted:
            if d.animation in (21,22,23):self.down=True
            if self.down and d.animation==2 and self.t<16 and abs(i.x-d.x)<=86:
                self.seq=keys('upC',self.back)
                self.converted=True
                self.t=0
        if self.t>=max(14,len(self.seq)):return None
        pad=self.seq[self.t] if self.t<len(self.seq) else guard(i,d)
        self.t+=1
        return pad
