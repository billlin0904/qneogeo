"""One-frame anchor snapshots. Never modify the live fighters or the source tape."""
import csv
import json
import sys
import tempfile
from pathlib import Path

from fixtures import fb, life, lab, ref, ROOT


def probe(c, tape, frame, mode, delay=0):
    d,i = fb.fighters(c.ram())
    x, hp, meter = i.x, life(i), c.ram()[0x84e2]
    row = dict(frame=frame, mode=mode, delay=delay, pressed=frame+delay+1, gap=abs(d.x-i.x), my_act=i.animation,
               enemy_act=d.animation, routine=hex(i.routine), freeze=i.hitstop,
               guard=c.ram()[0x8446], stock=meter)
    roll=cross=0
    act=0
    end=min(frame+45,len(tape))
    for j in range(frame,end):
        rec=tape[j]
        if j<frame+delay:
            key=int(rec['iori_pad'])
        elif j<frame+delay+4:
            key=64|257
        else:
            key=fb.guard(i,d)
        c.step(int(rec['daimon_pad']),key)
        d,i=fb.fighters(c.ram())
        if i.animation in (51,52,53,57,58,59) and not roll:
            roll=j+1
            act=i.animation
        if i.x<d.x and not cross:
            cross=j+1
    return dict(**row,first_roll=roll,act=act,cross=cross,end=end,
                spent=meter-c.ram()[0x84e2],taken=hp-life(i),travel=x-i.x,
                end_x=i.x,end_foe_x=d.x,sides_swapped=int(i.x<d.x),
                old_taken=hp-int(tape[end-1]['iori_hp']),
                old_dealt=int(tape[frame-1]['daimon_hp'])-int(tape[end-1]['daimon_hp']))


def run(out, delays=1):
    src=ROOT/'show10'
    proof=ref.read(src/'verified.json')
    assert ref.sha(src/'frames.csv')==proof['trace']
    state=src/'183.state'
    assert ref.sha(state)==proof['games'][3]['state']
    tape=[r for r in ref.rows(src/'frames.csv') if r['round']=='4']
    assert len(tape)==2711
    anchors={1113:'screenshot'}
    anchors.update({int(r['frame']):'blocked_JD' for r in tape[1112:] if r['block']=='1'})
    with lab() as c,tempfile.TemporaryDirectory() as td:
        c.load(state)
        for frame,r in enumerate(tape,1):
            c.step(int(r['daimon_pad']),int(r['iori_pad']))
            d,i=fb.fighters(c.ram())
            assert (d.animation,i.animation,life(d),life(i),d.x,i.x)==tuple(
                int(r[k]) for k in 'daimon_act iori_act daimon_hp iori_hp daimon_x iori_x'.split()),frame
            if frame in anchors:
                c.save(Path(td)/f'{frame}.state')
        data=[]
        for frame,mode in anchors.items():
            for delay in range(delays):
                c.load(Path(td)/f'{frame}.state')
                data.append(probe(c,tape,frame,mode,delay))
    with out.open('x',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(data[0]))
        wr.writeheader()
        wr.writerows(data)
    print('verified',len(tape),'anchors',len(data),'rolls',sum(bool(r['first_roll']) for r in data))
    print(json.dumps(data[0]))


if __name__=='__main__':
    run(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv)>2 else 1)
