"""Verify the recorded v4 decisions, game state, series counts and media.
Use KofAI Python in the experiment directory. No decisions are made for P1.
"""
import subprocess, hashlib, sys
from pathlib import Path
from probe import lab,fb,life,ref,OUT,BASE
from exit_guard import ExitGuard
import os
os.chdir(OUT/'show10')
import csv,json,collections as C,itertools as it
from pathlib import Path
def read(p):return json.loads(Path(p).read_bytes())
def frames(p):return [{k:int(v) if v and v.lstrip('-').isdigit() else v for k,v in z.items()} for z in csv.DictReader(open(p,encoding='utf-8-sig')) if z.get('events') is not None]
results=read('results.json') if Path('results.json').exists() else []
rows=frames('frames.csv')
rnd={n:list(rr) for n,rr in it.groupby(rows,lambda z:z['round'])}
plan=read('schedule.json')

def escapes(rr):
 for j,z in enumerate(rr):
  if z['rule'] not in ('ab_cancel','ab_forward') or j==0 or z['rule']==rr[j-1]['rule']:continue
  before=rr[j-1]
  def side(v):return v['iori_x']-v['daimon_x']
  seek=rr[j:j+45]
  act=57 if z['rule']=='ab_cancel' else 51
  entered=next((e['frame'] for e in seek[:6] if e['iori_act']==act),0)
  cross=next((e['frame'] for e in seek if side(e)*side(before)<0),0) if entered else 0
  window=rr[j:j+100]
  yield dict(game=z['round'],start=z['frame'],style=z['rule'],act=entered,cross=cross,
     cost=before['iori_meter']-min(v['iori_meter'] for v in seek[:8]),gap=z['before_gap'],hurt_45=sum(v['taken'] for v in seek),
     hurt_100=sum(v['taken'] for v in window),hit_100=sum(v['dealt'] for v in window),
     re_jump=next((v['frame'] for v in window if 3<=v['iori_act']<=9),0),
     punished=int(any(v['rule'] in ('ab_closeC','ab_punish') for v in window)),
     tagged=int(any(v['daimon_act']==209 and v['taken'] and 3<=v['iori_act']<=19 for v in window)),
     samples=len(window))
ab=[x for n,rr in rnd.items() for x in escapes(rr)]


def validate():
    assert len(results)==len(plan)==len(rnd)==10
    earlier={z['state'] for z in read(BASE/'show10/schedule.json')}
    assert len(earlier.union(z['state'] for z in plan))==20
    src=read('source.json')
    for f in ('exit_guard.py','direct.py','ab_worker.py'):
        assert src[f]==ref.sha(OUT/f)
    totals=[]
    with lab() as c:
        for n,item in enumerate(plan,1):
            state=Path(f"{item['lag']}.state")
            assert ref.sha(state)==item['state']
            c.load(state)
            ev=[]
            chains=[]
            b=ExitGuard(item['iori_seed'],ev.append)
            s=results[n-1]
            rr=rnd[n]
            assert len(rr)==s['frames']==s['video_ko']-s['video_first']+1
            assert s['game']==item['game']==n and s['specific']>0
            assert s['daimon_seed']==item['daimon_seed'] and s['iori_seed']==item['iori_seed']
            for t,z in enumerate(rr,1):
                assert t==z['frame']
                ram=c.ram()
                d,i=fb.fighters(ram)
                pad=b.process(d,i,z['original_pad'],ram[0x84e2],ram[0x82b1])
                assert (b.note,pad)==(z['rule'],z['iori_pad']),(n,t)
                c.step(z['daimon_pad'],pad)
                ram=c.ram()
                d,i=fb.fighters(ram)
                if z['dealt'] and (z['rule'].startswith('ab_') or n==9):
                    chains.append((t,i.animation,ram[0x82b1],z['dealt']))
                assert (d.x,i.x,life(d),life(i),d.animation,i.animation,ram[0x82e2],ram[0x84e2])==tuple(z[k] for k in
                      'daimon_x iori_x daimon_hp iori_hp daimon_act iori_act daimon_meter iori_meter'.split()),(n,t)
            assert (life(d),life(i))==(s['daimon'],s['iori'])
            assert ev==[json.loads(line) for line in Path(f'r{n:02}/bayes.jsonl').read_text().splitlines()]
            totals.append(dict(game=n,frames=len(rr),bayes=b.seen,ab_hits=chains))
    return totals

def media():
    mp=Path('Daimon-vs-Iori-Guard.mp4')
    mv=read('recording.json')
    video,audio=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(mp)]))['streams']
    assert video['codec_type']=='video' and audio['channels']==2
    assert abs(float(video['duration'])-float(audio['duration']))<.12
    assert int(video['nb_frames'])==mv['frames']==results[-1]['video_ko']+180
    pts=subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts_time','-of','csv=p=0',str(mp)])
    times=sorted(float(z) for z in pts.splitlines() if z.strip())
    assert len(times)==mv['frames']
    def at(z):
        t=times[z-1]
        return f'{int(t//60):02}:{int(t%60):02}.{int(t*1000)%1000:03}'
    return dict(video=video['codec_name'],frames=mv['frames'],audio=audio['codec_name'],duration=float(video['duration']),
            starts=[at(g['video_first']) for g in results],roll_times=[at(results[z['game']-1]['video_first']+z['start']-1) for z in ab])

if __name__=='__main__':
    totals=validate()
    av=media()
    stats=dict(rounds=totals,video=av,events=ab,trace=ref.sha(Path('frames.csv')),recording=ref.sha(Path('Daimon-vs-Iori-Guard.mp4')))
    with Path('verified_v4.json').open('x') as file:json.dump(stats,file,indent=2)
    print(len(rows),len(ab),av)
