"""Purely causal. Relative distances are signed until the comparison is made."""
AIR=(84,85,93,94,102,103,111,112,117,120,121,122,123,124)
FREE=(0,1,2,21,22,23,26,27,28,29,30,31,32,33,34,35,36,37,38,45,46,47)
NAMES=('keep','now','wait1','wait2','wait3','wait4')
FIELDS='gap speed motion height fall vy age eta blocked airgroup button short'.split()
def cue(hist):
    if len(hist)<4:return
    x,y,p,d=hist[-1]
    if p not in AIR or d not in FREE or y>=-1 or abs(x)>27:return
    prev=hist[-4]
    sign=1 if prev[0]>0 else -1
    gap=sign*x
    speed=(prev[0]-x)*sign/3
    if not (0<=gap<=4*speed and 1.0<=speed<=10):return
    age=0
    for z in reversed(hist):
        if z[2]!=p:break
        age+=1
    button=next((i for i,acts in enumerate(((84,85,120),(93,94,121),(102,103,122),(111,112,123))) if p in acts),4)
    features=[gap,round(speed,3),(hist[-2][0]-x)*sign,-y,y-prev[1],y-hist[-2][1],age,round(gap/speed,3),int(26<=d<=38),int(p in (85,94,103,112,117)),button,int(p>=120)]
    return sign,features

def new_key(option,dt,sign,x,y,p,d,original):
    # A short buffer bridges the instant at which world X is tied. Release
    # immediately on landing, hit, a different move, or a failed crossing.
    if not option or dt<option-1 or dt>7 or d not in FREE or p not in AIR or y>=-1:return original
    if x*sign>28 or x*sign < -12:return original
    return 128 if sign>0 else 64
