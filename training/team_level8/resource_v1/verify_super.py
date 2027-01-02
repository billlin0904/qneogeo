"""Fixture for Chizuru ACT mapping on the user's practice emulator."""
from probe import *
def main():
 t=imports()
 from options import motion
 from lab import flip
 rows=[]
 with t.Match(False) as m:
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  st=next(z for d in DEV[:12] for z in read(ROOT/str(d)/'samples.json') if z['ctx']=='space' and z['s']>=2 and z['who']==15 and z['clock']>25)
  for key,normal,activated in [('2141236A',176,182),('2141236C',177,182),('236236B',186,194),('236236D',187,194)]:
   for mode in (0,259):
    load(m,st);m.r[m.them+0x171]=1
    stream=[]
    for i,k in enumerate([mode]*4+[0]*60+motion(key)+[0]*78):
     m.step(k if m.face() else flip(k))
     r=m.sample()
     if not stream or r[2]!=stream[-1][0]:stream.append((r[2],r[6],bool(m.r[m.me+0xe1]&16)))
    target=activated if mode else normal
    assert any(act==target and s==st['s']-1-bool(mode) for act,s,_ in stream)
    rows.append(dict(input=key,max=bool(mode),act=target,trace=stream))
 save(OUT/'chizuru_acts.json',rows)
 print(len(rows),'ok')
if __name__=='__main__':main()
