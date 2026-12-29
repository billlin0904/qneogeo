"""Shared physical inputs for both the matrix and the live corner response."""
from guard import guard
A,B,C,D=1,256,2,512
ROWS=['backC','fastC','hopD','upC','jab','lowB','closeC','guard','roll','dpA','dpC']
COLS=['head','throw','low','cloud','bait']
def wall(d,i):
    return (i.x>=688 and d.x<i.x) or (i.x<=80 and d.x>i.x)
def context(cue,gap):
    return ('jd' if cue=='evade' else 'step')+('_close' if gap<=50 else '_reach')

def keys(name,back):
    fw=back^192
    if name in ('backC','fastC','hopD','upC'):
        delay=11 if name=='backC' else 5
        return [(0 if name=='upC' else back)|16]*4+[0]*(delay-4)+[D if name=='hopD' else C]*(14-delay)
    if name=='guard':return [back|32]*14
    if name=='roll':return [fw|A|B]*3
    if name=='jab':return [32|A]*3
    if name=='lowB':return [32|B]*3
    if name=='closeC':return [C]*3
    if name in ('dpA','dpC'):return [fw,32]+[fw|32|(A if name=='dpA' else C)]*3
    raise KeyError(name)
def abort(i,t):
    return t and (i.animation>=250 or i.hitstop>0 or i.hp>=128 or 70<=i.animation<80)
