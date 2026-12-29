"""Deterministic closed-loop log checks, followed by FBNeo input-only replay from each state."""
from lab import *
from guard import Guard
from ground import GroundGuard
from collections import Counter
from itertools import groupby
import csv,json,sys

def verify(folder):
    stage,hashes=ref.versions()
    games=ref.read(folder/'results.json')
    assert len(games)==10
    source=ref.read(folder/'source.json')
    patch=source.get('variant')=='ground'
    assert source['guard.py']==ref.sha(HERE/'guard.py')
    if patch:assert source['ground.py']==ref.sha(HERE/'ground.py')
    for name in ['worker.py','match.py']:
        assert source[name]==ref.sha((HERE if patch else folder)/name)
    total=0
    checks=[]
    with lab() as c:
        for n,rows in groupby(ref.rows(folder/'frames.csv'),lambda x:int(x['round'])):
            tape=list(rows)
            result=games[n-1]
            assert n==len(checks)+1 and result['game']==n and result['frames']==len(tape)
            state=folder/f'{119+n}.state'
            assert ref.sha(state)==ref.sha(HERE/'duel02'/state.name)
            assert ref.normalized(folder/f'r{n:02}/native_iori/policy.json')==stage
            c.load(state)
            g=GroundGuard() if patch else Guard()
            d,i=fb.fighters(c.ram())
            assert [d.character,i.character,life(d),life(i)]==[2,27,104,104]
            caught=blocked=False
            for t,r in enumerate(tape,1):
                check=g.process(d,i,int(r['original_pad']))
                assert (t,check,g.note)==(int(r['frame']),int(r['iori_pad']),r['rule']),(n,t,check,r)
                c.step(int(r['daimon_pad']),check)
                d,i=fb.fighters(c.ram())
                block=d.animation==123 and i.routine in (0x1d130,0x1d154) and i.contact_flags&96==32
                grab=400<=i.animation<500
                expect=(d.animation,i.animation,life(d),life(i),d.x,i.x,int(grab and not caught),int(block and not blocked))
                fields='daimon_act iori_act daimon_hp iori_hp daimon_x iori_x grabbed block'
                assert expect==tuple(int(r[k]) for k in fields.split()),(n,t,expect,r)
                blocked,caught=block,grab
            assert life(i)==result['iori'] and life(d)==result['daimon']
            checks.append(dict(game=n,state=ref.sha(state),frames=len(tape),terminal=ref.hashlib.sha256(c.ram()).hexdigest()))
            total+=len(tape)
    assert len(checks)==10
    with (folder/'verified.json').open('x') as f:
        json.dump(dict(games=checks,verified_frames=total,trace=ref.sha(folder/'frames.csv'),hashes=hashes),f,indent=2)
    print('Verified',folder.name,len(checks),total)
if __name__=='__main__':verify(HERE/sys.argv[1])
