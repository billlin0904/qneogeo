"""Per-form far game. Keep v1.3 near/mid, arbitration and ten-action far PPO."""
from hybrid13 import Neutral as Hybrid,root
from base12 import Band
from old11 import labels
import json
from functools import lru_cache

@lru_cache(maxsize=1)
def lookup():
    m=json.loads((root/'far14.json').read_text())
    assert m['actions']==labels and m['cols']=='cpu stand low rush jab jump_c far_d roll'.split()
    return m

def reaction(p):
    if 26<=p<=31:return 1
    if 35<=p<=37 or p in (21,22,23):return 2
    if p in (45,46,47):return 3
    if p in (80,81):return 4
    if p in (3,4,7,8,11,12,15,16,17,18,122,123):return 5
    if p in (107,108,109):return 6
    if 51<=p<=56:return 7
    return None

class Neutral(Hybrid):
    def __init__(self):
        super().__init__()
        self.form=None

    def choose(self,models,e,rng,events):
        _,d,p,g,y,h,k=e.hist[-1]
        if (95<=g<=148 and d in (0,1,2,21,22,23,46,47) and
            p in (0,1,2,21,22,23) and abs(y)<=3 and min(h,k)>0):
            # Arena always maps the opponent onto the first fighter block.
            form=f'{e.p.character:02d}-{e.r[0x82d7]}'
            if self.form!=form:
                data=lookup()
                self.old.bands[2]=Band(data['specific'].get(form,data['shared']))
                self.form=form
            events.append('far14:'+form)
        return super().choose(models,e,rng,events)

    def observe(self,e,events):
        if self.pending is None or self.pending[0]!=2:return super().observe(e,events)
        p=e.p.animation
        j=reaction(p)
        age=self.pending[1]
        if j is None and p<80 and not 48<=p<=50 and age<31:
            self.pending=(2,age+1)
            return
        # CPU is a residual proxy for other attacks or no clear action.
        if j is None and p<250 and not 48<=p<=50:j=0
        b=self.old.bands[2]
        b.see(j)
        self.pending=None
        events.append('neutral_seen:2:'+('censored' if j is None else lookup()['cols'][j]))
        events.append('bayes14:2:%.8f:%.8f'%(b.lam,b.loss))

