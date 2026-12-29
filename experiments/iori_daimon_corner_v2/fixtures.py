"""Build replay fixtures at pre-input states. Test tapes are never read by the policy builder."""
import sys, csv, json, itertools, hashlib, collections
from pathlib import Path
ROOT=Path(__file__).resolve().parent
V1=ROOT.parent/'iori_daimon_guard_v1'
sys.path.insert(0,str(V1))
from lab import fb,life,lab,ref
from ground import GroundGuard
from guard import guard

def wall(d,i):
    return (i.x>=688 and d.x<i.x) or (i.x<=80 and d.x>i.x)

def context(cue,gap):
    return ('jd' if cue=='evade' else 'step')+('_close' if gap<=50 else '_reach')

def extract(tag):
    root=V1/('duel03' if tag=='fit' else 'fresh10_live')
    dest=ROOT/tag
    dest.mkdir()
    verified=ref.read(root/'verified.json')
    assert ref.sha(root/'frames.csv')==verified['trace']
    summary=ref.read(root/'results.json')
    cases=[]
    frames=0
    with lab() as c:
        for n,items in itertools.groupby(ref.rows(root/'frames.csv'),lambda r:int(r['round'])):
            rows=list(items)
            s=root/(str(summary[n-1]['lag'])+'.state')
            assert verified['games'][n-1]['state']==ref.sha(s)
            c.load(s)
            g=GroundGuard()
            d,i=fb.fighters(c.ram())
            for j,r in enumerate(rows):
                pad=g.process(d,i,int(r['original_pad']))
                assert (g.note,pad)==(r['rule'],int(r['iori_pad']))
                if g.note in ('evade','step_down') and wall(d,i):
                    file=f'{n:02}-{j+1:04}.state'
                    c.save(dest/file)
                    gap=abs(d.x-i.x)
                    cases.append(dict(game=n,frame=j+1,case=file,sha=ref.sha(dest/file),cue=g.note,gap=gap,
                                      x=i.x,ctx=context(g.note,gap),d_act=d.animation,i_act=i.animation,dh=life(d),ih=life(i)))
                c.step(int(r['daimon_pad']),pad)
                d,i=fb.fighters(c.ram())
                assert (d.animation,i.animation,life(d),life(i),d.x,i.x)==tuple(int(r[k]) for k in 'daimon_act iori_act daimon_hp iori_hp daimon_x iori_x'.split())
                frames+=1
    assert verified['verified_frames']==frames
    (dest/'points.json').write_text(json.dumps(cases,indent=1))
    print(tag,frames,len(cases),collections.Counter(x['ctx'] for x in cases))
if __name__=='__main__':extract(sys.argv[1])
