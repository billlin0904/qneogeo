"""A team timeline, preserving the active fighter and the winner's carried health."""
from pathlib import Path
from dataclasses import replace
import json,sys,csv,subprocess
from team import ROLE,NAME,ORDER,HOME,save
from fight_review import load, NAMES,timestamp
from turning_points import publish


def recap(dest):
    results=json.loads((dest/'results.json').read_bytes())
    movie=dest/'Iori-Daimon-Chizuru-Level8.mp4'
    out=dest/'winrate'
    out.mkdir(exist_ok=False)
    # Shared HP trace reader has a single-player default. Retag each complete
    # round with its actual roster entry before computing turns and moves.
    raw,_=load(dest,movie=movie)
    data={}
    with (dest/'frames.csv').open(encoding='utf8') as stream:
        f=0
        for f,z in enumerate(csv.DictReader(stream),1):
            assert int(z['frame'])==f and int(z['p2'])==0
            if int(z['round_frame']):
                g=results[int(z['round'])-1]
                assert f==g['first']+int(z['round_frame'])-1
                assert int(z['who'])==g['who'] and int(z['cpu'])==g['cpu']
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))['streams']
    video,audio=(next(s for s in streams if s['codec_type']==t) for t in ['video','audio'])
    assert int(video['nb_frames'])==f and video['avg_frame_rate']=='60/1' and audio['channels']==2
    assert abs(float(video['duration'])-float(audio['duration']))<0.05
    lines=['# Level 8　家用團體戰','','[完整錄影](Iori-Daimon-Chizuru-Level8.mp4) · [勝率轉折回看](winrate/turning_points.html) · [逐幀按鍵](frames.csv)','',
           '八神庵 → 大門五郎 → 神樂千鶴。每局的血差估計只針對當前場上兩人，不代表全隊獲勝機率。保留遊戲的過關回復與換人。','',
           '|關卡|時間|我方|對手|開局 HP|結束 HP|結果|本關擊敗人數|','|---|---|---|---|---|---|---|---|']
    for g in results:
        n=g['round']; role=ROLE[g['who']]
        seq=raw['chizuru',n]
        assert len(seq)==g['frames'] and [seq[-1].hp,seq[-1].foe]==[g['hp'],g['enemy_hp']]
        data[role,n]=[replace(p,role=role) for p in seq]
        start=' : '.join(map(str,g['start_hp']));score=' : '.join(map(str,g['points']))
        lines.append(f"|{g['stage']}|[{timestamp((g['first']-1)/60)}](winrate/turning_points.html#{n}-1)|{NAME[g['who']]}|{g['enemy']}|{start}|{g['hp']} : {g['enemy_hp']}|{g['outcome']}|{score}|")
    publish(data,movie,out,NAMES)
    lines+=['','## 各角色戰績','']
    for who in ORDER:
        played=[g for g in results if g['who']==who]
        lines.append(f"- {NAME[who]}　"+('、'.join(str(sum(g['outcome']==v for g in played))+s for v,s in zip("WLD",(" 勝"," 敗"," 平"))) if played else '未上場'))
    lines+=['',f"影片 {timestamp(f/60)}，{f:,} 幀。60 fps，立體聲。共 {sum(g['frames'] for g in results):,} 個對戰幀。"]
    with (dest/'summary.md').open('x',encoding='utf8') as file:file.write('\n'.join(lines)+'\n')
    print('SUMMARY',dest,len(results),f,flush=True)


if __name__=='__main__':recap(Path(sys.argv[1]))
