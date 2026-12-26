"""Fail closed on dependency changes, missing coverage, invalid LP or excessive risk."""
import engine18
from options20 import *
from policy20 import *
from live20 import unsafe_grab
from train20 import load_cases
from audit19 import verify
def test():
    verify()
    assert unsafe_grab(0,36,48,0,0,255)
    assert unsafe_grab(0,17,40,-8,0,0)
    assert unsafe_grab(0,2,71,0,0,255)
    assert not unsafe_grab(0,0,61,0,0,255)
    spec=tables()[0,0,236]
    assert posture(spec,1)==posture(spec,2)==64
    for s in (1,-1):
        def step(r,d=0,hurt=False,stop=255,flags=0,p=236,g=55):
            return r.step(d,p,g,s,hurt,stop,flags)
        for name in ROWS:
            r=Response(name,0,0,236,spec)
            if name=='heavy':
                assert step(r)==32 and r.label=='214D'
                continue
            for _ in range(8):assert step(r)==orient(64,s)
            if name=='cover':
                assert step(r)==orient(64,s)
                continue
            assert step(r)==orient(385,s)
            for _ in range(26):step(r,51)
            step(r)
            assert bool(r.throw)==(name=='ab_throw')
        for name in ROWS:
            r=Response(name,0,0,236,spec)
            assert step(r,hurt=True) is None
            r=Response(name,0,0,236,spec)
            for _ in range(12):step(r,stop=5,flags=32)
            assert r.sent==0
    total=0
    for key,z in bank().items():
        b=Band(z)
        assert min(b.n@b.m)>=max(b.m@np.array(z['dual']))-1e-7
        for a in (0,1,2,3):
            b.see(a)
            assert b.c[a]==1 and b.q.argmax()==a
            pi,risk=mix(b,93,'mid',12,24,True)
            assert min(pi)>=0 and abs(sum(pi)-1)<1e-8 and risk<=.040001
            total+=1
    print('LP/Bayes checks',total)
    for tag,lo,hi in [('train',108,119),('check',132,143)]:
        cases=list(load_cases(tag));assert all(lo<=int(k[3])<=hi for k,_ in cases)
        assert len(set(k[:3] for k,_ in cases))==102
        print('verified',tag,len(cases))
    print('TEST OK')
if __name__=='__main__':test()
