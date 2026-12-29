"""FBNeo scripted responses matched across rows. No test-game tape used for fitting."""
from fixtures import ROOT,lab,fb,life,ref
from corner_moves import *
from concurrent.futures import ProcessPoolExecutor
import csv,sys,collections,os
T=90
EXTRA='--late' in sys.argv
def commands(name,d,i,style):
    b=guard(d,i)&192; f=b^192
    # Mirror all motions. The intended command can resolve differently depending on the input buffer.
    if name=='head':return [f]*[0,2,3,4][style]+[f|32|C]*5
    if name=='throw':return [f]*[0,2,4,6][style]+[f,f|32,32,b|32,b,f,f]+[f|C]*6
    if name=='feint':return [f]*style+[f|32,32]+[f|32|C]*6
    if name=='low':return [f]*[0,2,4,6][style]+[32|B]*4
    if name=='cloud':return [f]*[1,3,5,7][style]+[b,b,b|32,b|32,32,32,f|32,f|32,f]+[f|A]*6
    if name=='bait':return [b|32]*[16,21,26,31][style]+[f]*4+[f|32|C]*5
    raise KeyError(name)
def batch(pt, action_set=None):
    file=ROOT/'fit'/pt['case']
    assert ref.sha(file)==pt['sha']
    out=[]
    with lab() as c:
        for col in COLS:
            for style in range(4):
                for row in (action_set if action_set is not None else HOPS[1:] if EXTRA else ROWS):
                    if action_set is None and not EXTRA and row!='read' and pt['cue']=='step_down' and (ROOT/'probes.csv').exists():continue
                    c.load(file)
                    d,i=fb.fighters(c.ram())
                    assert (d.x-i.x)**2==pt['gap']**2
                    x=commands(col,d,i,style); move=Action(row,guard(i,d)&192);wait=int(pt['cue']=='evade')
                    grabbed=head=0; da=ia=0
                    for t in range(T):
                        if t>=wait and move is not None:
                            y=move.tick(d,i)
                            if y is None:move=None
                        else:y=None
                        if t and (d.animation>=250 or 70<=d.animation<80):x=[]
                        p=x[t] if t<len(x) else guard(d,i)
                        q=y if y is not None else guard(i,d)
                        c.step(p,q)
                        d,i=fb.fighters(c.ram())
                        if not da and 80<=d.animation<250:da=d.animation
                        if not ia and 80<=i.animation<250:ia=i.animation
                        if 400<=i.animation<500:grabbed=1
                        if d.animation in (129,209) and life(i)<pt['ih']:head=1
                        if not min(life(d),life(i)):break

                    dealt,taken=pt['dh']-life(d),pt['ih']-life(i)
                    out.append((pt['ctx'],pt['case'],col,style,row,da,ia,grabbed,head,dealt,taken,dealt-taken))
    return out
if __name__=='__main__':
    pts=ref.read(ROOT/'fit/points.json')
    with (ROOT/('late.csv' if EXTRA else 'actions.csv')).open('x',newline='') as f,ProcessPoolExecutor(max_workers=11) as pool:
        w=csv.writer(f);w.writerow('ctx case col style row da ia caught head dealt taken net'.split())
        for prev in (ref.rows(ROOT/'probes.csv') if (ROOT/'probes.csv').exists() else []):
            if not EXTRA and prev['ctx'].startswith('step') and prev['row']!='roll':w.writerow(prev.values())
        for j,rows in enumerate(pool.map(batch,pts),1):
            w.writerows(rows);f.flush();print('MEASURE',j,len(rows),flush=True)

