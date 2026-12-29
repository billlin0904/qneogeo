"""Replay an AES Chizuru log and fork only after a real block. No RAM writes."""
import csv
import json
import argparse
import sys
from pathlib import Path


def contact(m):
    return (m.r[m.me+0x125], m.r[m.them+0x125], m.r[m.them+0xe2] & 96)


def blocked(enemy, combo, a, b):
    # Require actual impact freeze, not merely a proximity guard pose.
    return 26 <= enemy <= 38 and not combo and 0 < b < 128 and 0 < a < 128


def read_blocks(src, audit_dir=None):
    """Index hitstop edges from the live log or a verified historical replay."""
    from collections import defaultdict
    src=Path(src)
    src=src/'frames.csv' if src.is_dir() else src
    games=defaultdict(list)
    if src.name!='frames.csv' or not src.exists():
        return games
    tests=defaultdict(dict)
    legacy=defaultdict(dict)
    if (src.parent/'joe-audit/paired.csv').is_file():
        with (src.parent/'joe-audit/paired.csv').open(encoding='utf-8-sig') as file:
            for r in csv.DictReader(file):
                if r['case'] in ('recorded','stand','roll'):
                    legacy[int(r['frame'])]['original' if r['case']=='recorded' else r['case']]=dict(
                        loss=int(r['taken']),frames=int(r['elapsed']))
    historical={}
    if audit_dir is None and (src.parent/'contacts.csv').is_file():
        audit_dir=src.parent
    if audit_dir and (Path(audit_dir)/'branches.csv').is_file():
        with (Path(audit_dir)/'branches.csv').open(encoding='utf-8-sig') as file:
            for r in csv.DictReader(file):
                tests[int(r['contact']),int(r['decision'])][r['case']]=dict(
                    loss=int(r['taken']),frames=int(r['elapsed']))
    if audit_dir:
        with (Path(audit_dir)/'contacts.csv').open(encoding='utf-8-sig') as file:
            for r in csv.DictReader(file):
                historical[int(r['frame'])]=r
    with src.open(encoding='utf-8-sig') as file:
        reader=csv.DictReader(file)
        fields=set(reader.fieldnames or [])
        if not {'opp_hp','new_decision'}<=fields or (not audit_dir and not {'stop','opp_stop'}<=fields):
            return games
        holding=False
        current=None
        for z in reader:
            if not int(z['round_frame']):
                holding=False
                current=None
                continue
            n,f=int(z['round']),int(z['frame'])
            rec=historical.get(f) if audit_dir else z
            guard=bool(rec) and blocked(int(z['opp_act']),int(z['combo']),int(rec['stop']),int(rec['opp_stop']))
            if current and int(z['new_decision']):
                if 'decision' not in current:
                    current.update(decision=f,action=z['action'],tests=tests.get((current['video'],f),{}))
                elif f-current['video']<=300:
                    current['more'].append((f,z['action']))
            if guard and not holding:
                current=dict(video=f,frame=int(z['round_frame']),more=[],legacy=legacy)
                games[n].append(current)
            holding=guard
    return games


def audit(src, out):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'chizuru'))
    from lab import Match, mask, flip
    meta=json.loads((src/'manifest.json').read_bytes())
    with (src/'frames.csv').open(encoding='utf-8-sig') as file:
        rows=[None]+[{k:int(v) if v.lstrip('-').isdigit() else v for k,v in z.items()}
                     for z in csv.DictReader(file)]
    cols='hp opp_hp my_act opp_act gap combo meter'.split()
    def check(m,z):
        if m.sample()[:7] != tuple(z[k] for k in cols):
            raise ValueError(f"replay diverged at {z['frame']}")
    out.mkdir(parents=True,exist_ok=False)
    trials=[]
    impacts=[]
    with Match(True) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):
            m.step(0)
        state=m.dir/'pivot.state'
        recent=0
        holding=False
        for f in range(1,len(rows)):
            z=rows[f]
            if f!=z['frame']:
                raise ValueError(f'missing F{f}')
            if not z['round_frame']:
                recent=0
                holding=False
            if recent and f-recent<=75 and z['new_decision']:
                prev=rows[f-1]
                # Preserve the preceding pads until the first new choice.
                # Replay even if an ordinary attack would finish the round earlier.
                n=0
                for k in range(f,min(f+90,len(rows))):
                    if not rows[k]['round_frame'] or rows[k]['round']!=z['round']:
                        break
                    n+=1
                if any(q['hp']<prev['hp'] for q in rows[f:f+n]):
                    m.c.save(state)
                    for label,button in [('original',None),('stand','4'),('crouch','1'),('roll','6AB')]:
                        first=0
                        for t in range(n):
                            if button:
                                p=mask('1' if label=='roll' and t>=3 else button)
                                m.step(p if m.face() else flip(p))
                            else:
                                m.step(rows[f+t]['p1'])
                                check(m,rows[f+t])
                            h,b,*_=m.sample()
                            if not first and h<prev['hp']:
                                first=f+t
                            if not min(h,b):
                                break
                        trials.append([z['round'],recent,f,z['action'],label,t+1,prev['hp']-h,prev['opp_hp']-b,first])
                        m.c.load(state)
                recent=0
            m.step(z['p1'])
            if not z['round_frame']:
                continue
            check(m,z)
            a,b,flag=contact(m)
            guard=blocked(z['opp_act'],z['combo'],a,b)
            if guard and not holding:
                impacts.append([z['round'],f,z['round_frame'],z['my_act'],z['opp_act'],a,b,flag])
                recent=f
            elif recent and (z['hp']<rows[f-1]['hp'] or (not guard and z['opp_hp']<rows[f-1]['opp_hp'])):
                recent=0
            holding=guard
    for name,fields,values in [
        ('contacts','game frame round_frame act opp_act stop opp_stop guard_flag',impacts),
        ('branches','game contact decision action case elapsed taken dealt first_damage',trials)]:
        with (out/(name+'.csv')).open('x',encoding='utf-8-sig',newline='') as file:
            writer=csv.writer(file)
            writer.writerow(fields.split())
            writer.writerows(values)
    print('checked',len(rows)-1,'frames, blocks',len(impacts),'forks',len(trials))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('src',type=Path)
    parser.add_argument('out',type=Path)
    audit(**vars(parser.parse_args()))
