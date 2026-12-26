"""Check one continuous AES recording against the controller's round log."""
import sys, json, csv, hashlib, subprocess, wave, array
from pathlib import Path
from itertools import groupby
from collections import Counter

base=Path(__file__).resolve().parent
root=(base/sys.argv[1]).resolve()
assert root.parent==base and root.name.startswith('sound-')
names=[r[1] for r in list(csv.reader((base.parent/'roster.csv').open(encoding='utf-8-sig')))[1:]]
rounds=json.loads((root/'results.json').read_bytes())
video=root/'Daimon-Level8.mp4'
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
    'stream=codec_type,width,height,channels,duration,nb_frames','-of','json',str(video)]))
v,a=info['streams']
assert v['codec_type']=='video' and (v['width'],v['height'])==(1326,776)
assert a['codec_type']=='audio' and a['channels']==2
duration=float(v['duration']);total=int(v['nb_frames'])
assert abs(float(a['duration'])-duration)<.1
with wave.open(str(root/'game.wav'),'rb') as w:
    assert w.getsampwidth()==2 and w.getnchannels()==2
    assert abs(w.getnframes()/w.getframerate()-duration)<.1
    peak=0
    while data:=w.readframes(48000):peak=max(peak,max(array.array('h',data)))
    assert peak>0
def stamp(frame):
    secs=int((frame-1)*duration/total)
    return f'{secs//60:02}:{secs%60:02}'
starts={g['end']-g['frames']+1:g for g in rounds}
ends={g['end']:g for g in rounds}
current=None
last=0
counters=Counter()
with (root/'frames.csv').open(encoding='utf-8-sig') as f:
    for i,r in enumerate(csv.DictReader(f),1):
        assert int(r['video_frame'])==i
        if i in starts:
            assert current is None
            current=starts[i]
            assert current['game']==last+1
            current['video_start']=i
            current['time']=stamp(i)
            current['name']='Ω 路卡爾' if current['final'] else names[current['cpu']]
            current['guard18']=current['cross19']=0
            current['clutch_frame']=0
            current['clutch_hp']=0
            current['clutch_enemy']=0
        if current:
            assert int(r['game'])==current['game'] and int(r['stage'])==current['stage']
            assert int(r['cpu'])==current['cpu'] and int(r['round_frame'])==i-current['video_start']+1
            for k in ('guard18','cross19'):current[k]+=r['events'].count(k+':')
            h,o=int(r['daimon_hp']),int(r['cpu_hp'])
            if current['win'] and h==current['daimon'] and 0<h<=15 and h<o and not current['clutch_frame']:
                current.update(clutch_frame=i,clutch_hp=h,clutch_enemy=o)
        if i in ends:
            assert current==ends[i]
            assert [int(r['daimon_hp']),int(r['cpu_hp'])]==[current['daimon'],current['opponent']]
            last=current['game']
            current=None
    assert i==total and last==len(rounds)
assert [r['stage'] for r in rounds]==sorted(r['stage'] for r in rounds)
stages=[]
for stage,ss in groupby(rounds,lambda r:r['stage']):
    assert stage==len(stages)+1
    pts=[0,0]
    group=list(ss)
    for g in group:
        assert max(pts)<2
        if g['daimon']>g['opponent']: pts[0]+=1
        elif g['daimon']<g['opponent']:pts[1]+=1
        assert g['points']==pts
    assert max(pts)==2
    if pts[1]==2 or g['final']:assert g==rounds[-1]
    stages.append((stage,g['name'],pts,group[0]['time']))
assert stages[-1][2][1]==2 or rounds[-1]['final']
cleared=rounds[-1]['final'] and stages[-1][2][0]==2
won=sum(r['daimon']>r['opponent'] for r in rounds)
lost=sum(r['daimon']<r['opponent'] for r in rounds)
with (root/'rounds.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rounds[0]));w.writeheader();w.writerows(rounds)
text=f"""# 大門 v1.9｜Level 8 家用單人模式

[一鏡到底錄影](Daimon-Level8.mp4) · [各回合起點與結算](rounds.csv) · [逐幀紀錄](frames.csv)

{'通關' if cleared else '止於第 '+str(stages[-1][0])+' 關 '+stages[-1][1]}。共 {won} 勝 {lost} 敗 {len(rounds)-won-lost} 和，計分單位為回合。P1 大門，先拿兩勝過關，輸一關即停止。錄影從選單開始，沒有續關、讀檔或拼接。時間為影片內的約略起點。

|關卡|對手|大門勝局|對手勝局|影片起點|
|---:|---|---:|---:|---:|
"""
for stage,name,points,t in stages:text+=f'|{stage}|{name}|{points[0]}|{points[1]}|{t}|\n'
text+="""
|回合|對手|影片起點|大門 HP|對手 HP|防禦高度修正|逆向改按|
|---:|---|---:|---:|---:|---:|---:|
"""
for g in rounds:
    text+=f"|{g['game']}|{g['name']}|{g['time']}|{g['daimon']}|{g['opponent']}|{g['guard18']}|{g['cross19']}|\n"
if any(g['clutch_frame'] for g in rounds):
    text+='\n## 殘血逆轉\n\n'
    for g in rounds:
        if g['clutch_frame']:
            text+=f"- 第 {g['stage']} 關對{g['name']}，影片 {stamp(g['clutch_frame'])} 至 {stamp(g['end'])}。大門剩 {g['clutch_hp']} HP，對手還有 {g['clutch_enemy']} HP，大門保住剩餘血量並拿下這回合。\n"
text+=f"""
共 {total:,} 格，長 {duration:.2f} 秒。影片畫格數、逐幀紀錄、回合計分及結算血量已逐項核對，立體聲音軌與影像時長相差 {1000*abs(float(a['duration'])-duration):.1f} 毫秒。防禦欄統計控制器改按事件，實際格擋另需接觸判定。

本次使用 take19.py 在每回合開始前補齊追擊狀態初始值，v1.9 凍結權重和規則保留。先前未進入對戰的啟動片段另存，未併入影片。
"""
(root/'summary.md').write_text(text,encoding='utf-8')
print(stages,won,lost,total,duration,info)
