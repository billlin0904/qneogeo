"""Check audiovisual recording and per-frame inputs for a completed Clark set."""
import ast,csv,json,subprocess,sys
from pathlib import Path
from collections import Counter
from itertools import groupby
from math import isclose
from statistics import mean
import wave,array
here=Path(__file__).resolve().parent
root=(here/sys.argv[1]).resolve()
assert root.parent==here and root.name.startswith('clark19-')
results=json.loads((root/'results.json').read_text())
assert [z['game'] for z in results]==list(range(1,11))
recording=root/'Daimon-v1.9-vs-Clark-L8-10.mp4'
out=subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,width,height,channels,duration,nb_frames','-of','json',str(recording)])
video,audio=json.loads(out)['streams']
assert video['codec_type']=='video' and (video['width'],video['height'])==(1326,776)
assert audio['codec_type']=='audio' and audio['channels']==2
assert abs(float(video['duration'])-float(audio['duration']))<.1
with (root/'frames.csv').open(encoding='utf-8') as f:
    frames=list(csv.DictReader(f))
assert len(frames)==int(video['nb_frames'])==sum(z['frames'] for z in results)
assert all(int(z['video_frame'])==i and z['cpu_external_pad']=='0' for i,z in enumerate(frames,1))
with wave.open(str(root/'game.wav'),'rb') as w:
    assert w.getnchannels()==2 and w.getsampwidth()==2
    assert abs(w.getnframes()/w.getframerate()-float(audio['duration']))<.1
    peak=0
    while data:=w.readframes(48000):peak=max(peak,max(array.array('h',data)))
    assert peak>0
table=[]
for i,group in groupby(frames,lambda z:int(z['round'])):
    z=results[i-1]
    rows=list(group)
    assert len(rows)==z['frames'] and all(int(u['frame'])==j for j,u in enumerate(rows,1))
    assert (int(rows[-1]['daimon_hp']),int(rows[-1]['clark_hp']))==(z['daimon'],z['clark'])
    events=Counter(e for u in rows for e in ast.literal_eval(u['events']))
    assert events['far14:11-0']==z['special_calls']
    assert (root/f'{99+i}.state').is_file()
    a,b=z['daimon'],z['clark']
    t=(int(rows[0]['video_frame'])-1)*float(video['duration'])/len(frames)
    table.append(dict(round=i,start=f'{int(t)//60:02}:{int(t)%60:02}',outcome='W' if a>b else 'L' if a<b else 'D',
        daimon_hp=a,clark_hp=b,frames=len(rows),special=z['special_calls'],observed=z['observed'],
        d4=events['clark_jd_D4'],guard18=sum(n for e,n in events.items() if e.startswith('guard18:')),
        cross19=sum(n for e,n in events.items() if e.startswith('cross19:'))))
with (root/'rounds.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
score=Counter(z['outcome'] for z in table)
totals={k:sum(z[k] for z in table) for k in ('special','observed','d4','guard18','cross19')}
print(score,totals,len(frames),video,audio,peak)
print('losses',[(z['round'],z['start'],z['clark_hp']) for z in table if z['outcome']=='L'])
text=f"""# 大門 v1.9 對克拉克　Level 8

大門 {score['W']} 勝、{score['L']} 敗、{score['D']} 和。P1 大門對 P2 電腦克拉克，10 個單回合開局，選角延遲 100–109，決策種子 9824–9833。每局重建策略記憶。

[完整錄影](Daimon-v1.9-vs-Clark-L8-10.mp4) · [逐局結果](rounds.csv) · [逐幀紀錄](frames.csv)

|局|影片起點（約）|勝方|大門 HP|克拉克 HP|專屬遠距判斷|起跳第 4 幀 D|防禦高度修正|逆向改按|
|---:|---|---|---:|---:|---:|---:|---:|---:|
"""
for z in table:
    winner={'W':'大門','L':'克拉克','D':'和局'}[z['outcome']]
    text+=f"|{z['round']}|{z['start']}|{winner}|{z['daimon_hp']}|{z['clark_hp']}|{z['special']}|{z['d4']}|{z['guard18']}|{z['cross19']}|\n"
text+=f"""
共 {len(frames):,} 幀。影片畫格數、逐幀按鍵和各局結算血量一致。已核對立體聲與影像長度。遠距判斷、早 D 和防禦欄統計控制器事件，不能直接當成命中或格擋次數。此次是 10 局展示，獨立於 5,100 局的版本比較。
"""
(root/'summary.md').write_text(text,encoding='utf8')
