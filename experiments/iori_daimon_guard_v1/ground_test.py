"""Paired first-decision branches at observed ground cues. Replay all inputs on both sides first."""
from lab import *
from ground import GroundGuard
from collections import Counter
from itertools import groupby
import csv
class Alt(GroundGuard):
    def __init__(self,aim='away'):
        super().__init__();self.mode=aim
    def aim(self,cue,d,i):
        back=fb.guard(i,d)&~32
        return {'away':back,'up':0,'toward':back^192,'auto':super().aim(cue,d,i)}[self.mode]
def run(source,dest):
    tape=ref.rows(source/'frames.csv')
    with lab() as c,tempfile.TemporaryDirectory() as tmp,dest.open('x',newline='') as f:
        out=csv.writer(f)
        out.writerow('game frame action gap mode first caught dealt taken'.split())
        for n,batch in groupby(tape,lambda x:int(x['round'])):
            game=list(batch)
            c.load(source/f'{119+n}.state')
            g=GroundGuard()
            import copy
            for j,r in enumerate(game):
                d,i=fb.fighters(c.ram())
                x,pad=int(r['daimon_pad']),int(r['iori_pad'])
                old=copy.copy(g)
                g.process(d,i,int(r['original_pad']))
                if g.note in ('ukemi','rush_grab','jab_block','step_down'):
                    start=Path(tmp)/'point.state'
                    c.save(start)
                    for mode in ('tape','away','up','toward','auto'):
                        c.load(start)
                        g2=Alt(mode)
                        g2.__dict__.update(old.__dict__)
                        h,v=life(i),life(d)
                        first=caught=0
                        for k,row in enumerate(game[j:j+62]):
                            q,z=fb.fighters(c.ram())
                            y=int(row['iori_pad'])
                            if mode!='tape' and k<15:
                                y=g2.process(q,z,y)
                            c.step(int(row['daimon_pad']),y)
                            q,z=fb.fighters(c.ram())
                            if 400<=z.animation<500 and not caught:caught=q.animation
                            if not first and life(z)<h:first=k+1
                            if not min(life(z),life(q)):break
                        out.writerow([n,j+1,g.note,abs(d.x-i.x),mode,first,caught,v-life(q),h-life(z)])
                    c.load(start)
                c.step(x,pad)
                q,z=fb.fighters(c.ram())
                assert (q.animation,z.animation,life(q),life(z))==tuple(int(r[k]) for k in ('daimon_act','iori_act','daimon_hp','iori_hp')),(n,j)
            f.flush()
    rows=ref.rows(dest)
    for cue in sorted(set(r['action'] for r in rows)):
        for mode in ('tape','away','up','toward','auto'):
            a=[r for r in rows if r['mode']==mode and r['action']==cue]
            print(cue,mode,len(a),sum(int(r['caught'])>0 for r in a),sum(int(r['dealt']) for r in a),sum(int(r['taken']) for r in a))
if __name__=='__main__':run(HERE/'duel02',HERE/sys.argv[1])
