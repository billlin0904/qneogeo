from pathlib import Path
import csv
import engine18 as eng
from counter21 import GuardHistory, Live
eng.Live=Live
root=Path(__file__).resolve().parent
old=root/'chizuru21-20261227-034753'
seen={}
history=None
with (old/'frames.csv').open() as f:
    for z in csv.DictReader(f):
        i,t=int(z['round']),int(z['frame'])
        if t==1: history=GuardHistory()
        move=history.observe(*(int(z[k]) for k in ('daimon_act','chizuru_act','distance','daimon_stop','daimon_contact')))
        if move:seen[i,t+1]=move
with (root.parent/'punish'/'cases.csv').open(encoding='utf-8-sig') as f:
    assert set(seen)=={(int(z['round']),int(z['start'])) for z in csv.DictReader(f)}, seen
assert list(seen.values()).count('tenchi')==15
print('HISTORY OK',len(seen))
def run(c,r,net,neutral):
    for i in (1,2):
        c.load(old/f'{149+i}.state')
        rows=eng.fight(c,r,net,neutral,0,169999+i)
        t=next(f for j,f in seen if j==i)
        move=seen[i,t]
        print('FIRST',t,[(row[0],row[-1]) for row in rows if 'chi21:' in row[-1]][:3])
        with (old/'frames.csv').open() as f:
            data=(z for z in csv.DictReader(f) if int(z['round'])==i)
            print('DIFF',next(((row[:7],z['frame'],z['daimon_pad'],z['action'],z['daimon_act'],z['chizuru_act']) for row,z in zip(rows,data) if row[1]!=int(z['daimon_pad']) or row[5]!=int(z['daimon_act']) or row[6]!=int(z['chizuru_act'])),None))
        assert next(row[0] for row in rows if 'chi21:' in row[-1])==t
        assert 'chi21:'+move in rows[t-1][-1]
        hits=[row[0] for row in rows[t-1:t+35] if row[5] in (142,155) and 400<=row[6]<500]
        assert hits and rows[t+80][4]<rows[t-2][4],(i,t,move,hits,rows[t-1:t+40:5])
        print('LIVE OK',i,t,move,hits[0])
eng.launch(run)
