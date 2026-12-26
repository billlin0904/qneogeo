"""Check ten live games against v2.1 by frame, add chapters by packet timestamp."""
import csv, json, wave, ast, gzip, subprocess, sys, time, hashlib, math
from pathlib import Path
from collections import Counter
from itertools import groupby
from array import array
here=Path(__file__).resolve().parent
series=(here/sys.argv[1]).resolve()
assert series.parent==here and series.name.startswith('chizuru21-')
raw=series/'Daimon-v2.1-vs-Chizuru-L8-10.mp4'
final=series/'Daimon-v2.1-vs-Chizuru-L8-10-chapters.mp4'
def probe(p):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_chapters','-show_streams','-show_format','-of','json',str(p)],encoding='utf8'))
def tc(t):
    m,s=divmod(int(t),60)
    return f'{m:02d}:{s:02d}'
def csvfile(name,rows):
    with (series/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def compare(records,frames):
    table=[];offset=0
    for i,group in groupby(frames,lambda r:int(r['round'])):
        rows=list(group);result=records[i-1]
        idx=30+102*(i-1)
        runs=here.parent/'runs'
        meta=json.loads((runs/f'{idx:04}.json').read_bytes())
        data=(runs/f'{idx:04}.csv.gz').read_bytes()
        assert hashlib.sha256(data).hexdigest()==meta['trace']
        old=list(csv.DictReader(gzip.decompress(data).decode('utf8').splitlines()))
        assert i==len(table)+1==result['game'] and result['daimon_seed']==meta['seed']==169999+i
        assert meta['side']==0 and meta['cpu']==15 and meta['ex']==0
        assert (series/f'{149+i}.state').is_file()
        assert len(rows)==len(old)==result['frames']==meta['frames']
        fields=dict(frame='frame',daimon_pad='pad',daimon_hp='hp',chizuru_hp='opp',daimon_act='d',chizuru_act='p',daimon_x='dx',chizuru_x='px',action='action')
        for f,(r,ref) in enumerate(zip(rows,old),1):
            assert int(r['video_frame'])==offset+f and int(r['frame'])==f
            assert r['cpu_external_pad']=='0' and r['cpu_form']=='0'
            for k,src in fields.items():assert r[k]==ref[src],(i,f,k,r[k],ref[src])
        events=Counter(ev for r in rows for ev in ast.literal_eval(r['events']))
        assert events['far14:15-0']==result['special_calls']
        hp1,hp2=result['daimon'],result['chizuru']
        assert (hp1,hp2)==(meta['hp'],meta['opp'])
        table.append(dict(round=i,opening=idx,seed=result['daimon_seed'],first_frame=offset+1,frames=len(rows),
          end_frame=offset+len(rows),outcome=meta['outcome'],end_type='TIME' if min(hp1,hp2)>0 else 'KO',daimon_hp=hp1,chizuru_hp=hp2,
          priority=sum(v for k,v in events.items() if k.startswith('priority21:')),
          ab_sent=events['send20:6AB'],punish_sent=events['send20:punish'],heavy_sent=events['send20:214D'],
          special_far=result['special_calls'],observations=result['observed']))
        offset+=len(rows)+60
    assert len(table)==len(records)
    return table,offset
def main():
    records=json.loads((series/'results.json').read_bytes())
    assert len(records)==10
    with (series/'frames.csv').open(encoding='utf8') as f:
        frames=list(csv.DictReader(f))
    table,n=compare(records,frames)
    info=probe(raw)
    v,a=info['streams'][:2]
    dur=float(a['duration'])
    assert (v['codec_name'],v['width'],v['height'],int(v['nb_frames']))==('h264',1326,776,n)
    assert (a['codec_name'],a['channels'])==('aac',2) and abs(float(v['duration'])-dur)<.1
    # FFmpeg writes B frames in decode order, chapter marks follow screen presentation order.
    stamps=sorted(float(p['pts_time']) for p in json.loads(subprocess.check_output(
      ['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','json',str(raw)]))['packets'])
    assert len(stamps)==n and min(y-x for x,y in zip(stamps,stamps[1:]))>0
    starts=[stamps[z['first_frame']-1] for z in table]+[float(v['duration'])]
    assert abs(starts[0])<.1
    meta=[';FFMETADATA1','title=KOF 98｜大門 v2.1 對神樂千鶴｜Level 8 十局']
    with wave.open(str(series/'game.wav'),'rb') as w:
        assert w.getnchannels()==2 and w.getsampwidth()==2 and abs(w.getnframes()/w.getframerate()-dur)<.1
        for i,z in enumerate(table):
            x,y=starts[i:i+2]
            z.update(time=tc(x),pts_ms=round(1000*x))
            assert abs(x-(z['first_frame']-1)*dur/n)<.1
            w.setpos(round(max(0,x)*w.getframerate()))
            audio=array('h',w.readframes(int(min(15,y-x)*w.getframerate())))
            assert max(audio)>10
            meta.extend(['[CHAPTER]','TIMEBASE=1/1000',f'START={max(0,round(1000*x))}',f'END={round(1000*y)}',f'title=第 {i+1:02} 局'])
    chapter=series/'chapters.ffmeta'
    chapter.write_text('\n'.join(meta)+'\n',encoding='utf-8')
    if not final.exists():
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(raw),'-f','ffmetadata','-i',str(chapter),
           '-map','0:v:0','-map','0:a:0','-map_chapters','1','-map_metadata','1','-c','copy','-movflags','+faststart',str(final)],check=True)
    done=probe(final)
    assert len(done['chapters'])==10
    assert max(abs(float(c['start_time'])-starts[i]) for i,c in enumerate(done['chapters']))<.003
    for orig,copy in zip([v,a],done['streams'][:2]):
        assert orig['nb_frames']==copy['nb_frames'] and abs(float(orig['duration'])-float(copy['duration']))<.005
    # Preserve the fine-grained source timestamps during decode verification.
    checked=subprocess.run(['ffmpeg','-nostdin','-xerror','-v','error','-i',str(final),'-map','0:v:0','-map','0:a:0','-fps_mode:v','passthrough','-enc_time_base:v','1:90000','-f','null','-'],check=True,stderr=subprocess.PIPE)
    assert not checked.stderr,checked.stderr[:200]
    csvfile('rounds.csv',table)
    score=Counter(z['outcome'] for z in table)
    text=['# 大門 v2.1 對神樂千鶴｜Level 8 十局','',f'[播放完整對戰]({final.name}) · [逐局時間表](rounds.csv) · [逐幀輸入](frames.csv)','',
          f"大門 {score['W']} 勝、{score['L']} 敗、{score['D']} 和。大門在 1P，神樂千鶴在 2P，由 Level 8 電腦控制。依序取 5,100 局比較中大門在左對神樂的前 10 個開局，從開局存檔重新實打，每局重設策略記憶，保留遊戲原聲和即時面板。這 10 局已包含在原比較中。",'',
          '|局|起點|勝方|大門 HP|神樂 HP|專屬防守優先|前 AB 送鍵|反抓送鍵|','|---:|---:|---|---:|---:|---:|---:|---:|']
    for z in table:
        winner={'W':'大門','L':'神樂','D':'和局'}[z['outcome']]
        winner+='（時間到）' if z['end_type']=='TIME' else '（KO）'
        text.append(f"|{z['round']}|{z['time']}|{winner}|{z['daimon_hp']}|{z['chizuru_hp']}|{z['priority']}|{z['ab_sent']}|{z['punish_sent']}|")
    text+=['',f"共 {len(frames):,} 幀對戰，逐幀比對按鍵、決策、角色動作、雙方血量與座標，全部相符。每局結算後保留 60 幀收尾，影片共 {n:,} 幀，長度約 {tc(dur)}。逐幀表的 video_frame 從 1 開始，只列對戰期間。送鍵次數不代表命中。"]
    r3,r5=table[2],table[4]
    turn=next(r for r in frames if r['round']=='5' and r['chizuru_hp']=='23')
    assert turn['daimon_hp']=='87' and r5['chizuru_hp']==23 and r5['daimon_hp']==0
    assert all(r['chizuru_hp']=='23' for r in frames if r['round']=='5' and int(r['frame'])>=int(turn['frame']))
    marker=tc(stamps[int(turn['video_frame'])-1])
    text.extend(['','## 回看位置','',
        f"- {r3['time']} 第 3 局，大門剩 {r3['daimon_hp']} HP、神樂剩 {r3['chizuru_hp']} HP，時間到。",
        f"- {r5['time']} 第 5 局開始。{marker}（F{turn['frame']}）大門 87 HP、神樂 23 HP。神樂從這裡到 KO 都沒有再失血。"])
    (series/'summary.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
    print(score,tc(dur),len(frames),n,final.stat().st_size,len(done['chapters']),flush=True)
if __name__=='__main__':main()
