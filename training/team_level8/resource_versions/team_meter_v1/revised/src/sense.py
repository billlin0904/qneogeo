"""Public pre-input observations. 1P only. Also used on private practice clones."""
from base import *
CAP={27:3,2:4,15:5}
ORDER=(27,2,15)
BONUS={27:0,2:1,15:0}
READY={0,1,2,21,22,23,24,45,46,47}
def stock_after(w,s):
 return min(CAP[w]+1,s+BONUS[w]) if w!=15 else 0
def s16(r,i):return ((r[i]+256*r[i+1]+32768)%65536)-32768
def guard(m):
 from after_guard import impact
 return impact(m.r,m.me)
def max_on(r,a):
 # MAX mode bit, as opposed to the old customer-facing move effect byte.
 return int(bool(r[a+0xe1]&16))
def trigger(m):
 r,a,b=m.r,m.me,m.them
 h,q,x,y,g,c,s,z,flag=m.sample()
 w=r[a+112]
 if w not in CAP or not 1<=s<=CAP[w] or not 0<min(h,q)<=max(h,q)<=104:return
 if guard(m):return 'defend'
 if x not in READY or flag or 0<z<128 or c or r[a+0x1d7]:return
 if g>=158 and not max_on(r,a) and abs(s16(r,a+38)-s16(r,b+38))<7:return 'space'
 if 0<g<=47 and abs(s16(r,a+38)-s16(r,b+38))<=5 and not r[b+0x1d7] and y<250 and not (0<r[b+0x125]<128):return 'close'
def state(m,ctx):
 r,a,b=m.r,m.me,m.them
 h,q,x,y,g,c,s,z,flag=m.sample();w=r[a+112]
 return dict(who=w,foe=r[b+112],hp=h,oh=q,x=x,y=y,g=g,s=s,os=r[b+0x1e2],
             gauge=r[a+0xe9],ogauge=r[b+0xe9],activated=max_on(r,a),omax=max_on(r,b),
             clock=r[0xa83b]//16*10+r[0xa83b]%16,edge=min(s16(r,a+24),768-s16(r,a+24)),
             guard=r[a+0x146],ctx=ctx,carry=stock_after(w,s),left=2-ORDER.index(w))
def cell(st):
 return '%s/%s/%s'%(st['who'],st['ctx'],'last' if st['s']==1 else 'multi')
