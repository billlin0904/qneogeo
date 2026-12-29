"""Recover real, pre-input decision states without changing either player's meter."""
from pathlib import Path
import csv, itertools, json, sys
from collections import Counter
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'iori_daimon_corner_v2'
sys.path.insert(0,str(BASE))
from fixtures import ref, fb, lab, life, V1
from guard import READY, BLOCK
from corner_moves import wall

SETS={'a':V1/'duel03','b':V1/'fresh10_live','holdout':BASE/'show10'}

def dump(path,rows):
    with Path(path).open('x', newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def extract(c,folder,tag):
    root=SETS[tag]
    verify=ref.read(root/'verified.json')
    assert verify['trace']==ref.sha(root/'frames.csv')
    games=ref.read(root/'results.json')
    records=[]
    for n,rows in itertools.groupby(ref.rows(root/'frames.csv'),lambda r:int(r['round'])):
        src=root/f"{games[n-1]['lag']}.state"
        assert ref.sha(src)==verify['games'][n-1]['state']
        c.load(src)
        prev=-100
        for t,r in enumerate(rows,1):
            c.step(int(r['daimon_pad']),int(r['iori_pad']))
            d,i=fb.fighters(c.ram())
            assert (d.animation,i.animation,life(d),life(i),d.x,i.x)==tuple(int(r[k]) for k in
                'daimon_act iori_act daimon_hp iori_hp daimon_x iori_x'.split()), (tag,n,t)
            if not wall(d,i) or min(life(i),life(d))==0:continue
            gap=abs(d.x-i.x)
            if tag=='holdout' and n==4 and t==1113:mode='screen'
            elif int(r['block']) and i.hitstop==10 and i.routine in BLOCK and gap<=82:mode='block'
            elif (d.animation==81 and 88<=gap<=120 and abs(d.y-i.y)<=3 and
                  i.routine in READY and max(i.hitstop,d.hitstop)<=0 and t-prev>24):
                mode='neutral';prev=t
            else:continue
            name=f'{tag}-{n:02}-{t:04}.state'
            c.save(folder/name)
            records.append(dict(case=name,set=tag,game=n,frame=t,mode=mode,meter=int(r['iori_meter']),
                                x=i.x,gap=gap,da=d.animation,ia=i.animation,stop=i.hitstop,
                                guard=c.ram()[0x8446],sha=ref.sha(folder/name)))
        assert t==games[n-1]['frames']
    print(tag,len(records),Counter((r['mode'],int(r['meter']>0),r['gap']<=50) for r in records),flush=True)
    return records

if __name__=='__main__':
    folder=HERE/sys.argv[1]
    folder.mkdir()
    with lab() as c:
        records=[r for tag in SETS for r in extract(c,folder,tag)]
    dump(folder/'states.csv',records)
