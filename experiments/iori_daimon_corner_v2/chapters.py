"""Index the recording by round, using the encoded presentation time of each frame."""
import csv
import json
import sys
import subprocess
from collections import Counter
from pathlib import Path

def run(*args):
    return subprocess.check_output(list(map(str,args)),encoding='utf8')

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def stamp(t):
    return f'{int(t)//60:02}:{t%60:06.3f}'

def times(file):
    values=run('ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','csv=p=0',file)
    return sorted(float(x.strip().split(',')[0]) for x in values.splitlines() if x.strip())

def chapters(root):
    games=read(root/'results.json')
    recording=read(root/'recording.json')
    verified=read(root/'verified.json')
    assert len(games)==len(verified['games'])==10
    video=root/'Daimon-vs-Iori-Guard.mp4'
    final=root/'Iori-Corner-v2-vs-Daimon-10.mp4'
    t=times(video)
    assert len(t)==recording['frames']
    duration=recording['samples']/recording['rate']
    assert abs(t[-1]-duration)<.05
    marks=[t[g['video_first']-1] for g in games]+[duration]
    meta=[';FFMETADATA1','title=KOF 98｜AI 大門 v2.1 專屬打法 vs AI 八神 版邊防摔 v2']
    for n,(a,b) in enumerate(zip(marks,marks[1:]),1):
        meta+=['[CHAPTER]','TIMEBASE=1/1000',f'START={round(a*1000)}',f'END={round(b*1000)}',f'title=第 {n:02} 局']
    path=root/'chapters.ffmeta'
    path.write_text('\n'.join(meta)+'\n',encoding='utf8')
    if not final.exists():
        run('ffmpeg','-nostdin','-v','error','-n','-i',video,'-i',path,'-map','0:v:0','-map','0:a:0',
            '-map_metadata','1','-map_chapters','1','-c','copy','-movflags','+faststart',final)
    details=json.loads(run('ffprobe','-v','error','-show_chapters','-show_streams','-of','json',final))
    assert len(details['chapters'])==10
    assert all(abs(float(ch['start_time'])-start)<.003 for ch,start in zip(details['chapters'],marks))
    v,a=details['streams'][:2]
    assert (v['codec_name'],a['codec_name'],a['channels'])==('h264','aac',2)
    assert abs(float(v['duration'])-float(a['duration']))<.06
    assert int(v['nb_frames'])==len(t)
    assert max(abs(x-y) for x,y in zip(times(final),t))<.003
    with (root/'grabs.csv').open() as f:
        grabs=list(csv.DictReader(f))
    totals=Counter()
    for g in games:
        totals.update({k:v for k,v in g.items() if isinstance(v,int)})
    wins=Counter(g['result'] for g in games)
    act=Counter(x['daimon_act'] for x in grabs)
    assert totals['throw']==len(grabs) and totals['tenchi']==act['155']
    # Follow-ups in the same Arashi no Yama are separate animation entries on the HUD.
    spells=Counter()
    for j,entry in enumerate(grabs):
        code=entry['daimon_act']
        if code in ('173','176') and entry['action'] in ('storm2','storm3'):
            prev=grabs[j-1]
            assert prev['round']==entry['round'] and 0<int(entry['frame'])-int(prev['frame'])<200
            assert (prev['daimon_act'],code) in [('169','173'),('173','176')]
        else:
            spells[entry['round']]+=1
    lines=['# AI 八神版邊防摔 v2 對 AI 大門 v2.1｜全新開局十局','',
           f"[開啟十章完整版]({final.name})　{stamp(duration)}，{v['width']} × {v['height']}，遊戲雙聲道與右側面板。",
           '',f"八神 **{wins['W']} 勝 {wins['L']} 敗 {wins['D']} 和**。擋住 {totals['jd_guard']} 次跳 D，面板記錄 {len(grabs)} 段投技受創。嵐之山的後續兩段併回起手後共 {sum(spells.values())} 次，其中天地返 {act['155']} 次。大門使用對八神的專屬遠距策略 {totals['specific']} 次。",
           '', '大門為 P1，八神為 P2。上方比分與左側遊戲血條依此排列，右側曲線按大門的血量差估算本局勝率。兩邊各自即時選招，八神看不到大門本幀的指令。',
           '', '## 逐局結果','',
           '|局|影片起點|勝方|大門 HP|八神 HP|八神擋跳 D|版邊選招|受投段數|合併嵐之山後|其中天地返|大門專屬決策|',
           '|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for g,begin in zip(games,marks):
        winner={'W':'八神','L':'大門','D':'平手'}[g['result']]
        lines.append(f"|{g['game']}|{stamp(begin)}|{winner}|{g['daimon']}|{g['iori']}|{g['jd_guard']}|{g['corner']}|{g['throw']}|{spells[str(g['game'])]}|{g['tenchi']}|{g['specific']}|")
    lines+=['', '版邊選招是八神根據對方動作做出避投反應的次數。對方可能改出其他招，不能把每次反應都算成躲掉一次投技。',
            '', '## 被抓時間索引','', '|局|影片時間|局內幀|大門動作|八神 ACT|前一幀距離|','|---:|---:|---:|---|---:|---:|']
    for row in grabs:
        code=row['daimon_act']
        name={'155':'天地返','139':'抓雲投','142':'切株返','169':'嵐之山起手','173':'嵐之山第二段','176':'嵐之山第三段'}.get(code,'')
        lines.append(f"|{row['round']}|{stamp(t[int(row['video_frame'])-1])}|F{row['frame']}|{name} ACT {code}|{row['iori_act']}|{row['before_gap']}|")
    lines+=['','被摔以八神進入 ACT 400–499 的第一幀計，包含空中追投和倒地追加。動作名稱未核實時只列動作碼。','',
            '## 核對紀錄','',
            f"開局 {games[0]['lag']}–{games[-1]['lag']}，大門種子 {games[0]['daimon_seed']}–{games[-1]['daimon_seed']}，八神種子 {games[0]['iori_seed']}–{games[-1]['iori_seed']}。逐局檢查存檔雜湊、種子與上輪不重疊，沿用原本兩邊的模型，八神改用版邊防摔 v2。這十局是新開局觀察，沒有同開局的舊版對照。",
            '', f"用 FBNeo 逐幀重播 {verified['verified_frames']:,} 幀，核對八神防摔送鍵、雙方動作與 HP、X 座標、格擋及被摔事件。錄影另保留每局結算後的畫面，共 {len(t):,} 幀。",
            '', '[按鍵與逐幀狀態](frames.csv) · [被抓事件](grabs.csv) · [開局與種子](schedule.json) · [重播檢核](verified.json)']
    (root/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('MP4',stamp(duration),len(t),v['duration'],a['duration'],len(details['chapters']),wins,act)

if __name__=='__main__': chapters(Path(__file__).resolve().parent/sys.argv[1])
