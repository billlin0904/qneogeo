"""Follow-up diagnostic. Holding one guard direction is never used by the solver."""
from common import *
from lock import verify
from collections import Counter

def main():
    verify()
    assert all(digest(ROOT/a/'policy.json')==h for a,h in read(ROOT/'frozen.json').items())
    setup()
    step=v.step
    trials=[]
    try:
        for split in ('dev','blind'):
            samples={x['hit_ram']:x for x in panel(split)}
            for z in load('normal',split):
                if z['mode']!='yuri' or z['reply']!='stand':continue
                t=-z['rise']
                held=switched=None
                def guard_only(s,pa,pb):
                    nonlocal t,held,switched
                    if t==3:
                        assert pb in (64,128)
                        held=pb
                    if 3<=t<=40:
                        if held!=pb and switched is None:switched=t
                        pb=held
                    t+=1
                    return step(s,pa,pb)
                v.step=guard_only
                try:
                    fixed=get_module('normal').branch(samples[z['hit_ram']],'yuri','stand')
                finally:v.step=step
                assert (z['rise'],z['start'])==(fixed['rise'],fixed['start'])
                def result(v):
                    return next((k for f,k,a,n in v['events'] if a==183 and k in ('dealt','dealt_guard')),'no_contact')
                trials.append(dict(split=split,family=z['family'],guard=held,change_frame=switched,entry=z['entry'],
                        cross=z['crossed'],adaptive=result(z),fixed=result(fixed),first_act=fixed['first_act']))
    finally:r.c.close()
    assert len(trials)==69
    put(ROOT/'yuri_fixed_direction.csv',trials)
    print(Counter((q['split'],q['adaptive'],q['fixed']) for q in trials))
if __name__=='__main__':main()
