"""Solver, feedback, frame offsets and live CPU integration smoke checks."""
import engine18 as eng
from live_far import Live,Readout,fields,tables_far
from timing import *
eng.Live=Live
def test():
    assert eligible(108,8,140,115,29,0,255)
    assert not eligible(108,7,140,115,29,0,255)
    assert not eligible(108,8,140,115,46,0,255)
    assert not eligible(108,8,140,115,29,32,255)
    assert not eligible(99,0,131,131,1,0,255)
    assert not eligible(170,4,145,126,35,0,10)
    for s in [-1,1]:
        q=Route('stump',108,s,71,82)
        assert [q.step(29,108,s,71,82) for j in range(13)]==list(command('stump','C',s,hold=2,press=4))
        assert q.step(142,426,s,71,82)==0
        assert q.step(142,408,-s,71,64)==0
        assert q.step(142,315,-s,71,64)==0
        for j in range(40):assert q.step(0,326,-s,71,64)==0
        assert q.step(0,326,-s,71,64)==orient(128,-s)
        assert q.step(128,260,-s,71,45) is None
        assert q.ev==['grip','landed','anchor','quake','quake_hit']
    q=Route('stump',108,1,71,82)
    assert q.step(29,108,1,71,82)==64 and q.step(266,108,1,62,82) is None
    r=Readout();ev=[]
    for p in [108,108,0,3,108,0,108,426,170,171,171,0,3]:
        r.observe(p,144,ev)
    assert r.count==3 and r.bands[108].total==2 and r.bands[170].total==1 and r.bands[108].q[2]>.25
    for p,b in r.bands.items():
        assert b.loss<=.040001 and abs(b.pi.sum()-1)<1e-8
        assert tables_far()[p]['gap']<1e-7
    print('UNIT OK',ev,flush=True)
def run(c,r,net,neutral):
    seen=0
    for i in [3,9]:
        eng.setup(c,r,0,149+i,15,0)
        rows=eng.fight(c,r,net,neutral,0,169999+i)
        events=[(z[0],z[13]) for z in rows if 'farx:' in z[13]]
        picked=[z for z in events if 'farx:pick' in z[1]]
        print('SMOKE',i,picked[:3],[(f,x) for f,x in events if 'farx:obs' not in x and 'farx:censor' not in x][:8],flush=True)
        seen+=sum('farx:quake_hit' in x for _,x in events)
    assert seen>0
    print('LIVE PASS',seen)
if __name__=='__main__':
    test()
    eng.launch(run)
