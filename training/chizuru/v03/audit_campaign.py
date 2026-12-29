"""Read-only checks of an existing v0.3+G recording. Write one new review file."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import json
import subprocess
import numpy as np
from strategy import blend,GAMMA
from cover import COLS, ROWS, FREE_ACT
from cover_driver import CONFIG
from lab import ROOT,Match,digest


def read_csv(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def verify_prefix(folder,previous):
    meta=json.loads((previous/'manifest.json').read_bytes())
    current=json.loads((folder/'manifest.json').read_bytes())
    for key in ('model_sha256','seed','menu','level','points','slot','intro','version','core','runtime'):
        assert meta[key]==current[key],key
    for key,value in meta['source'].items():
        if Path(key).name!='single_live.py':
            assert current['source'][key]==value,key
    count=0
    for file in ('frames.csv','guard_updates.jsonl','decisions.jsonl','contacts.csv'):
        with (previous/file).open('rb') as old,(folder/file).open('rb') as new:
            for i,line in enumerate(old,1):
                assert line==new.readline(),(file,i)
                if file=='frames.csv':
                    count=i-1
    assert count>0
    return count


def replay_log(manifest,frames,rounds):
    """Reproduce the match from power-on using only the recorded P1 inputs."""
    from single_live import check_aes_opening,menu
    menu_keys=menu()
    starts={g['first']:g for g in rounds}
    ends={g['end']:g for g in rounds}
    assert len(starts)==len(ends)==len(rounds)
    played=0
    with Match(False) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(manifest['intro']):
            m.step(0)
        expected=0
        for n,row in enumerate(frames,1):
            assert int(row['p2'])==0
            if n in starts:
                game=starts[n]
                assert check_aes_opening(m,game['cpu'])==game['boss']
                assert game['cpu']==m.r[0x8370] and expected==0
                expected=1
            k=int(row['p1'])
            if not expected:
                assert k==(menu_keys[n-1] if n<=len(menu_keys) else 0)
            m.step(k)
            assert int(row['round_frame'])==expected
            if expected:
                assert int(row['round'])==game['round']
                observed=m.sample()[:7]
                assert observed==tuple(int(row[z]) for z in ('hp','opp_hp','my_act','opp_act','gap','combo','meter')),n
                played+=1
                if n in ends:
                    assert observed[:2]==(game['hp'],game['enemy_hp']) and expected==game['frames']
                    expected=0
                else:
                    expected+=1
    assert not expected and played==sum(g['frames'] for g in rounds)
    return played


def inspect(folder,previous=None):
    manifest=json.loads((folder/'manifest.json').read_bytes())
    rounds=json.loads((folder/'results.json').read_bytes())
    assert (manifest['level'],manifest['points'],manifest['version'])==(8,2,'v0.3+G')
    assert all(digest(ROOT/name)==sha for name,sha in manifest['source'].items())
    assert all(digest(ROOT.parent/'winrate_review'/name)==sha for name,sha in manifest['telemetry'].items())
    assert manifest['model_sha256']==digest(ROOT/'runs/v03/model/chizuru_ppo.pt')
    prefix=verify_prefix(folder,previous) if previous else 0
    assert rounds[0]['cpu']!=15
    assert max(rounds[-1]['points'])==2 and (rounds[-1]['boss'] or rounds[-1]['points'][1]==2)
    movie=next(folder.glob('Chizuru-*-Level8.mp4'))
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))
    v,a=(next(s for s in meta['streams'] if s['codec_type']==ty) for ty in ('video','audio'))
    frames=read_csv(folder/'frames.csv')
    assert int(v['nb_frames'])==len(frames) and all(int(r['frame'])==k for k,r in enumerate(frames,1))
    assert int(a['channels'])==2 and abs(float(a['duration'])-float(v['duration']))<.05
    assert (v['width'],v['height'],v['avg_frame_rate'])==(1280,720,'60/1')
    check=subprocess.run(['ffmpeg','-nostdin','-v','info','-xerror','-i',str(movie),'-af','volumedetect',
        '-f','null','-'],capture_output=True,check=True)
    volume=check.stderr.split(b'mean_volume: ')[-1].split(b' dB')[0]
    assert -85<float(volume)<=0
    played=replay_log(manifest,frames,rounds)
    decisions=[c for c in map(json.loads,(folder/'decisions.jsonl').read_text().splitlines()) if c['source']=='cover']
    log=folder/'guard_updates.jsonl'
    events=list(map(json.loads,log.read_text().splitlines())) if log.exists() else []
    tables=json.loads(CONFIG.read_bytes())['tables']
    for t in tables.values():
        for k in ('p','q','M'):
            t[k]=np.array(t[k])
    stats=defaultdict(lambda:[0,0,0,0])
    counts=defaultdict(lambda:np.zeros(len(COLS)))
    seen=set()
    issues=[]
    changed=[]
    for e in sorted(decisions+events,key=lambda z:z['frame']):
        f=e['frame']
        row=frames[f-1]
        n=int(row['round'])
        current=counts[int(row['cpu'])]
        if 'response' in e:
            assert (n,e['decision']) in seen
            current*=GAMMA
            current[COLS.index(e['response'])]+=1
            assert np.allclose(current,e['counts'])
            stats[n][1]+=1
            continue
        seen.add((n,int(row['round_frame'])))
        assert frames[f-2]['my_act']==str(e['game']['trigger']['act'])
        p,q,info=blend(tables[e['game']['table']],current,np.ones(len(ROWS),bool))
        assert np.allclose(q,e['game']['policy']) and info['q']==e['game']['q']
        choose=lambda w:ROWS[np.searchsorted(np.cumsum(w),e['u']*np.sum(w),side='right')]
        assert choose(q)==e['action']
        stats[n][0]+=1
        stats[n][2]+=int(info['shift']>1e-7)
        different=choose(p)!=choose(q)
        stats[n][3]+=int(different)
        base=frames[f-2]
        end=min(f+89,rounds[n-1]['end'])
        assert rounds[n-1]['first']<=f<=end
        after=frames[end-1]
        drop=int(base['hp'])-int(after['hp'])
        if different:
            action=choose(q)
            pads=[]
            for z in frames[f-1:min(f-1+115,rounds[n-1]['end'])]:
                if pads and z['new_decision']=='1':
                    break
                pads.append(int(z['p1']))
            change='抽到不同防守方案'
            if action=='check_rush':
                window=frames[f-1:f-1+len(pads)]
                change='已送下 A' if 33 in pads else '沒有送下 A'
                if not any(45<=int(y['opp_act'])<=47 for y in window):
                    change+='，未見前衝'
                hurt=next((i for i,y in enumerate(window) if int(y['hp'])<int(base['hp'])),None)
                if hurt is not None:
                    y=window[hurt]
                    change+=f"。第一次失血在 F{y['round_frame']}，距離 {y['gap']}，神樂 ACT {y['my_act']}，對手 ACT {y['opp_act']}"
                    if not any(int(z['my_act']) in FREE_ACT for z in window[:hurt+1]):
                        change+='，收手後至此還沒出現可動動作碼'
            changed.append(f"- [第 {n} 局 F{row['round_frame']}](winrate/turning_points.html#{n}-{row['round_frame']})"
                           f"　{choose(p)} → {action}，{change}。此後 {end-f+1} 幀損失 {drop} HP。")
        if drop>0:
            issues.append((drop,n,int(base['round_frame']),e['action'],f-1))
    total=np.sum(list(stats.values()),axis=0) if stats else [0]*4
    final=rounds[-1]
    text=['# 神樂千鶴 v0.3+G　家用 Level 8 實戰','',
          f"[一鏡到底]({movie.name}) · [勝率轉折](winrate/turning_points.html) · [逐幀紀錄](frames.csv)",'',
          f"共 {len(rounds)} 局。第 {final['stage']} 關對{final['enemy']}，比分 {final['points'][0]} 比 {final['points'][1]}，"+
          ('過關。' if final['outcome']=='W' else '落敗停止，未續關。'),'',
          f"影片 {len(frames):,} 幀，1280 × 720，60 fps，立體聲，平均音量 {float(volume):.1f} dBFS。音畫長度差 {abs(float(a['duration'])-float(v['duration']))*1000:.1f} 毫秒。影格數和逐幀紀錄一致，影片完整解碼通過。",'',
          f'以全新模擬器從開機只重送 1P 按鍵，{played:,} 個實戰幀的雙方血量、動作、距離、連擊與氣珠全部相符。2P 由模擬器控制。','',
          '|關卡|局|對手|神樂 HP|對手 HP|結果|被擋選招|觀測更新|配比改變|抽樣改選|',
          '|---|---|---|---:|---:|---|---:|---:|---:|---:|']
    for g in rounds:
        n=g['round']
        text.append(f"|{g['stage']}|[{n}](winrate/turning_points.html#{n})|{g['enemy']}|{g['hp']}|{g['enemy_hp']}|{g['outcome']}|"+'|'.join(map(str,stats[n]))+'|')
    if prefix:
        text+=['',f'前一次在進入最終頭目時因開場檢查停止。本次從開機重新連續錄製，沒有讀檔、續關或接片。前 {prefix:,} 幀與[前次紀錄](../{previous.name}/frames.csv)逐列相同，決策、接觸和貝氏觀測也一致。']
    text+=['',f'防守賽局觸發 {total[0]} 次，有效觀測 {total[1]} 次，配比改變 {total[2]} 次。同一抽樣值比對固定納許有 {total[3]} 次選項改變。逐次核對折扣計數、後驗、混合配比與抽樣結果。','',
          '## 收手後 90 幀內仍有失血的片段','',
          '包含削血及後續新攻防，不能直接認定為確反。按損血量排序。','']
    if changed:
        text[-4:-4]=['### 抽樣改選與實際按鍵','',*changed,'']
    for loss,n,f,key,t in sorted(issues,reverse=True):
        text.append(f'- [第 {n} 局 F{f}](winrate/turning_points.html#{n}-{f})　影片第 {t} 幀，{key}，損失 {loss} HP。')
    if not issues:
        text.append('本次未記到。')
    text+=['','## 各局最高連擊','',
           '面板「最高」是整趟累計紀錄。此處分局重算遊戲連擊計數，只列兩段以上，從首次達到最大段數前約兩秒開始看。','']
    running=0
    for g in rounds:
        first,last=g['first'],g['end']
        mark=max(range(first,last+1),key=lambda i:int(frames[i-1]['combo']))
        peak=int(frames[mark-1]['combo'])
        running=max(running,peak)
        assert running==g['max_combo']
        if peak<2:
            continue
        cue=max(first,mark-120)
        sec=(cue-1)/60
        n=g['round']
        text.append(f"- [{int(sec//60):02d}:{sec%60:06.3f}](winrate/turning_points.html#{n}-{cue-first+1})"
                    f"　第 {n} 局對{g['enemy']}，F{mark-first+1} 記到 {peak} 連擊。")
    with (folder/'guard_review.md').open('x',encoding='utf8') as file:
        file.write('\n'.join(text)+'\n')
    print('PASS',len(frames),len(rounds),float(v['duration']),float(volume),list(total),issues[:3])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--previous',type=Path)
    args=parser.parse_args()
    inspect(args.folder,args.previous)
