"""Recheck all active game frames from cold boot, including the player changes."""
from pathlib import Path
import csv,json,subprocess,sys
from team import ORDER,HOME,Match,digest,ready,menu


def audit(dest):
    meta=json.loads((dest/'manifest.json').read_bytes())
    for path,expected in meta['hashes'].items():
        source=HOME.parents[1]/path
        snapshot=dest/'source'/source.name
        if source.parent==HOME and snapshot.is_file():
            source=snapshot
        assert digest(source)==expected,path
    keys=menu(meta['menu'])
    rounds=json.loads((dest/'results.json').read_bytes())
    n=0
    changes=[]
    with Match(False) as m,(dest/'frames.csv').open(encoding='utf8') as f:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        for i,z in enumerate(csv.DictReader(f),1):
            rf=int(z['round_frame'])
            pad=int(z['p1'])
            assert int(z['p2'])==0 and int(z['frame'])==i
            if i<=len(keys):assert pad==keys[i-1]
            if rf==1:
                g=rounds[len(changes)]
                prev=rounds[len(changes)-1] if changes else None
                slot=prev['points'][1] if prev and prev['stage']==g['stage'] else 0
                assert ready(m) and g['first']==i and g['who']==m.r[0x8170]==ORDER[slot]
                assert g['cpu']==m.r[0x8370] and tuple(g['start_hp'])==m.sample()[:2]
                changes.append([i,g['who'],g['cpu'],g['start_hp']])
            m.step(pad)
            if rf:
                n+=1
                assert i==g['first']+rf-1
                assert m.sample()[:7]==tuple(int(z[k]) for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter')),i
                assert int(z['clock_bcd'])==m.r[0xa83b]
                if i==g['end']:assert (g['hp'],g['enemy_hp'])==m.sample()[:2]
    assert len(changes)==len(rounds) and n==sum(g['frames'] for g in rounds)
    movie=dest/'Iori-Daimon-Chizuru-Level8.mp4'
    check=subprocess.run(['ffmpeg','-nostdin','-v','info','-xerror','-i',str(movie),'-af','volumedetect','-f','null','-'],capture_output=True,check=True)
    level=float(check.stderr.split(b'mean_volume: ')[-1].split(b' dB')[0])
    assert -85<level<=0
    result=dict(frames=i,active=n,rounds=len(changes),openings=changes,mean_dBFS=level)
    with (dest/'verification.json').open('x') as f:json.dump(result,f,indent=2)
    print('PASS',i,n,len(changes),level)


if __name__=='__main__':audit(Path(sys.argv[1]))
