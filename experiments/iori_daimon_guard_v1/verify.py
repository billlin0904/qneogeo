"""Compare the three policies with the same original input tape through first hit+85."""
from lab import *
from guard import Guard
import csv,hashlib
from dataclasses import replace
def run():
    tapes=data()
    cases=[]
    with lab() as c:
        for n,tape in tapes.items():
            hit=next(int(row['frame']) for row in tape if int(row['iori_hp'])<104)
            prefix=[]
            for arm in ('original','high','guard'):
                c.load(LATE/f'{99+n}.state')
                g=Guard()
                first=grab=jump=kick=blocked=0
                act=None
                for t,row in enumerate(tape[:hit+85],1):
                    before=c.ram()
                    d,i=fb.fighters(before)
                    orig=int(row['iori_pad'])
                    x=int(row['daimon_pad'])
                    y=orig if arm=='original' else high(d,i,orig) if arm=='high' else g.process(d,i,orig)
                    if arm=='high':prefix.append(hashlib.sha256(before).digest())
                    if arm=='guard' and not jump:assert hashlib.sha256(before).digest()==prefix[t-1]
                    if g.note=='evade':jump=t
                    if g.note=='air_C' and not kick:kick=t
                    c.step(x,y)
                    d,i=fb.fighters(c.ram())
                    if arm=='original':
                        assert (d.animation,i.animation,life(d),life(i))==tuple(int(row[k]) for k in ('daimon_act','iori_act','daimon_hp','iori_hp'))
                    if t==hit:blocked=int(i.routine in (0x1d130,0x1d154) and i.contact_flags&96==32)
                    if d.animation==155 and 400<=i.animation<500 and not grab:grab=t
                    if not first and life(i)<104:first=t
                cases.append(dict(game=n,arm=arm,contact=hit,blocked=blocked,evade=jump,C=kick,first_grab=grab,first_loss=first,
                                  taken=104-life(i),dealt=104-life(d),last=t))
    for mode in ('original','high','guard'):
        rows=[x for x in cases if x['arm']==mode]
        print(mode, {key:sum(r[key] for r in rows) for key in ('blocked','taken','dealt')},[r['game'] for r in rows if r['first_grab']])
    assert all(x['blocked'] for x in cases if x['arm']=='guard')
    early={x['game'] for x in cases if x['evade'] and x['evade']<=x['contact']+30}
    print('first escape',sorted(early),'second jump escape',[r['game'] for r in cases if r['evade']>r['contact']+30])
    assert early=={1,2,6,8,9}
    assert sum(x['taken'] for x in cases if x['arm']=='high')==59
    assert all(not x['taken'] and not x['first_grab'] for x in cases if x['arm']=='guard' and x['evade'])
    # Negative controls for character lock, busy states, grounded counter, jump D and side.
    j=replace(i,character=27,routine=0x13ac8,animation=0,hitstop=-1,hp=103,x=200,y=216)
    enemy=replace(d,character=2,routine=0x14704,animation=123,x=150,y=180,hp=103)
    assert Guard().process(enemy,j,160)==128
    assert Guard().process(replace(enemy,x=250),j,96)==64
    assert Guard().process(replace(enemy,character=0),j,160)==160
    for pad in (1,2,256,512,0,130):assert Guard().process(enemy,j,pad)==pad
    for x in (replace(j,routine=0x1b2c4),replace(j,hitstop=4)):
        assert Guard().process(enemy,x,160)==160
    for act in (7,123,97,155):
        g=Guard();g.process(enemy,replace(j,routine=0x1d154,animation=30,contact_flags=32),160)
        assert g.process(replace(enemy,y=j.y,animation=act),j,160)==(128 if act==123 else 160)
        assert g.hop is None
    with (HERE/'verification.csv').open('x',newline='') as fh:
        out=csv.DictWriter(fh,fieldnames=list(cases[0]));out.writeheader();out.writerows(cases)
if __name__=='__main__':run()
