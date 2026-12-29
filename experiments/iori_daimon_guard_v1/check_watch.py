"""Audit the live series against its own precommitted schedule and input traces."""
import csv
import json
import sys
from collections import Counter
from itertools import groupby
from lab import HERE, fb, lab, life, ref
from ground import GroundGuard

def verify(root):
    games = ref.read(root/'results.json')
    plan = ref.read(root/'schedule.json')
    locked = ref.read(HERE/'duel03/source.json')
    src = ref.read(root/'source.json')
    assert src.pop('viewer')==ref.sha(HERE/'watch_guard.py') and src==locked
    for name in ('match.py','ground.py','guard.py','worker.py'):
        assert ref.sha(HERE/name)==src[name]
    cfg,hashes = ref.versions()
    old = ref.read(HERE/'duel03/results.json')
    assert len(plan)==10 and len({x['state'] for x in plan})==10
    for field in ('lag','daimon_seed','iori_seed'):
        assert len({x[field] for x in plan})==10
        assert not {x[field] for x in old}.intersection(x[field] for x in plan)
    prior = {ref.sha(p) for path in (HERE/'duel02', HERE/'duel03',ref.LATE,ref.EARLY) for p in path.glob('*.state')}
    assert not prior.intersection(x['state'] for x in plan)
    assert len(games)==10
    checks,grabs = [],[]
    start=1
    with lab() as c:
        for n,rows in groupby(ref.rows(root/'frames.csv'),lambda row:int(row['round'])):
            tape=list(rows)
            game,task=games[n-1],plan[n-1]
            assert len(checks)+1==n==game['game']==task['game']
            assert all(game[k]==task[k] for k in ('lag','daimon_seed','iori_seed'))
            assert game['frames']==len(tape)==game['video_ko']-game['video_first']+1
            assert game['video_first']==start
            start=game['video_ko']+1+(96 if n<10 else 180)
            policy=root/f'r{n:02}/native_iori/policy.json'
            assert cfg==ref.normalized(policy) and ref.read(policy)['seed']==task['iori_seed']
            state=root/f"{task['lag']}.state"
            assert ref.sha(state)==task['state']
            c.load(state)
            d,i=fb.fighters(c.ram())
            assert (d.character,i.character,life(d),life(i))==(2,27,104,104)
            guard=GroundGuard()
            caught=blocked=False
            tally=Counter()
            for f,r in enumerate(tape,1):
                pad=guard.process(d,i,int(r['original_pad']))
                assert (f,pad,guard.note)==(int(r['frame']),int(r['iori_pad']),r['rule']),(n,f)
                c.step(int(r['daimon_pad']),pad)
                d,i=fb.fighters(c.ram())
                block=d.animation==123 and i.routine in (0x1d130,0x1d154) and i.contact_flags&96==32
                grab=400<=i.animation<500
                expect=(d.animation,i.animation,life(d),life(i),d.x,i.x,int(grab and not caught),int(block and not blocked))
                fields='daimon_act iori_act daimon_hp iori_hp daimon_x iori_x grabbed block'
                assert expect==tuple(int(r[k]) for k in fields.split()),(n,f)
                if grab and not caught:
                    grabs.append([n,f,game['video_first']+f-1,d.animation,i.animation,r['before_gap'],r['daimon_action']])
                blocked,caught=block,grab
                tally['tenchi']+=int(expect[6] and d.animation==155)
                tally['throw']+=expect[6]
                tally['jd_guard']+=expect[7]
                tally['specific']+=int('far14:27-0' in r['events'])
                tally['evade']+=int(r['rule']=='evade')
                tally['ground']+=int(r['rule'] in ('step_down','ukemi','rush_grab','jab_block'))
            assert life(i)==game['iori'] and life(d)==game['daimon']
            assert game['result']==('W' if life(i)>life(d) else 'L' if life(i)<life(d) else 'D')
            assert all(game[k]==v for k,v in tally.items())
            checks.append(dict(game=n,frames=len(tape),state=task['state'],terminal=ref.hashlib.sha256(c.ram()).hexdigest()))
    assert len(checks)==10 and ref.read(root/'recording.json')['frames']==start-1
    with (root/'grabs.csv').open('x',newline='') as stream:
        w=csv.writer(stream)
        w.writerow('round frame video_frame daimon_act iori_act before_gap action'.split())
        w.writerows(grabs)
    total=sum(x['frames'] for x in checks)
    with (root/'verified.json').open('x') as stream:
        json.dump(dict(verified_frames=total,games=checks,hashes=hashes,trace=ref.sha(root/'frames.csv')),stream,indent=2)
    print('Verified', total, 'frames', len(grabs), 'captures')

if __name__=='__main__': verify(HERE/sys.argv[1])
