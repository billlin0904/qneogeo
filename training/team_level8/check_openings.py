"""Check the handoff against a complete recorded AES team run, without editing it."""
import csv,json,sys
from pathlib import Path
from team import Match,ready

def check(dest):
    meta=json.loads((dest/'manifest.json').read_bytes())
    rounds=json.loads((dest/'results.json').read_bytes())
    points=[]
    with Match(False) as m,(dest/'frames.csv').open(encoding='utf8') as f:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        pos=0
        for row in csv.DictReader(f):
            i=int(row['frame'])
            g=rounds[pos]
            prev=rounds[pos-1]['end'] if pos else 0
            if len(points)==pos and i>prev+155 and ready(m):
                assert g['who']==m.r[0x8170] and g['cpu']==m.r[0x8370]
                points.append(dict(round=pos+1,first=i,old=g['first'],lead=g['first']-i,
                                   hp=list(m.sample()[:2]),old_hp=g['start_hp']))
                m.c.save(m.dir/f'open{pos}.state')
            if i==g['first']:
                assert len(points)==pos+1 and m.sample()[:2]==tuple(g['start_hp'])
                pos+=1
                if pos==len(rounds):break
            m.step(int(row['p1']))
        assert len(points)==len(rounds)
        for j,point in enumerate(points):
            m.c.load(m.dir/f'open{j}.state')
            assert ready(m)
            for t in range(1,max(3,point['lead'])+1):
                m.step(64)
                if t==1:assert m.r[0xa83a]<70
                if m.sample()[2] and 'back_act_after' not in point:point['back_act_after']=t
                if t==point['lead']:point['back_hp']=list(m.sample()[:2])
            assert point['back_act_after']<=2,point
            print(point)
    with (dest/'opening_check.json').open('x') as f:json.dump(points,f,indent=2)

if __name__=='__main__':check(Path(sys.argv[1]))
