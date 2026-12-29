"""Check the uninterrupted native run, telemetry and exclusions; never play a match."""
from lab import *
import csv,subprocess as sp,collections
def read(path):
    with path.open(encoding='utf8') as f:return list(csv.DictReader(f))

def audit(base):
    old=json.loads((ROOT/'scratch/original_weights.json').read_bytes())
    assert len(old)==68 and all(digest(p)==sha for p,sha in old.items())
    print('unchanged checkpoints',len(old))
    dest=base/'challenge'
    model=base/'model'
    stats=read(model/'training.csv')
    ep=read(model/'episodes.csv')
    picks=read(model/'decisions.csv')
    assert len(stats)==64 and len(picks)==16384
    assert digest(model/'initial.pt')!=digest(model/'chizuru_ppo.pt')
    print('train',stats[-1],'complete',len(ep))
    print('episodes',collections.Counter(a['outcome'] for a in ep))
    if not dest.exists():return
    meta=json.loads((dest/'manifest.json').read_bytes())
    assert meta['model_sha256']==digest(model/'chizuru_ppo.pt') and meta['seed']==981599
    assert all(digest(ROOT/k)==v for k,v in meta['source'].items())
    frames=read(dest/'frames.csv')
    video=dest/'Chizuru-Level8.mp4'
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(video)]))['streams']
    assert len(streams)==1
    v=streams[0]
    assert (v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']))==(1280,720,'60/1',len(frames))
    assert all(int(r['frame'])==n and r['p2']=='0' for n,r in enumerate(frames,1))
    rounds=json.loads((dest/'results.json').read_bytes())
    pts=[0,0];stage=1
    n=0
    for j,row in enumerate(rounds):
        block=frames[row['first']-1:row['end']]
        assert len(block)==row['frames']
        assert all(int(z['round_frame'])==i+1 and int(z['stage'])==stage and int(z['cpu'])==row['cpu'] for i,z in enumerate(block))
        h,p=int(block[-1]['hp']),int(block[-1]['opp_hp'])
        assert (h,p)==(row['hp'],row['enemy_hp'])
        if h!=p:pts[int(h<p)]+=1
        assert row['points']==pts
        if j<len(rounds)-1:
            assert pts[1]<2 and not(pts[0]==2 and row['boss'])
            if pts[0]==2:stage+=1;pts=[0,0]
        n+=len(block)
    assert pts[1]==2 or (pts[0]==2 and rounds[-1]['boss'])
    assert n==sum(r['round_frame']!='0' for r in frames)
    assert len(frames)-rounds[-1]['end']==(265 if pts[1]==2 else 530)
    print('video',len(frames),v['duration'],digest(video))
    print('rounds',rounds[-3:])
    print('supers',[(z['frame'],z['my_act'],z['action']) for last,z in zip(frames,frames[1:])
          if z['my_act'] in ['176','187'] and last['my_act']!=z['my_act']])
    print('end points',pts,'verified')
if __name__=='__main__':audit(Path(sys.argv[1]))
