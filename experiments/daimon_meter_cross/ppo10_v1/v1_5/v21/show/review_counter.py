"""Check ten live games against v2.1 up to each divergence, add chapters by packet timestamp."""
import csv, json, wave, ast, gzip, subprocess, sys, time, hashlib, math
from pathlib import Path
from collections import Counter
from itertools import groupby
from array import array
here=Path(__file__).resolve().parent
series=(here/sys.argv[1]).resolve()
assert series.parent==here and series.name.startswith('counter21-')
raw=series/'Daimon-counter21-vs-Chizuru-L8-10.mp4'
final=series/'Daimon-counter21-vs-Chizuru-L8-10-chapters.mp4'
def probe(p):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_chapters','-show_streams','-show_format','-of','json',str(p)],encoding='utf8'))
def tc(t):
    m,s=divmod(int(t),60)
    return f'{m:02d}:{s:02d}'
def csvfile(name,rows):
    with (series/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
old=here/'chizuru21-20261227-034753'
names={'tenchi':'天地返','stump':'切株返'}

def read(folder,name):
    with (folder/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def audit(rows, i):
    # Require both a matching real grab ACT pair and an HP decrease inside that throw.
    triggers=[]
    for n,z in enumerate(rows):
        tag=next((a[6:] for a in ast.literal_eval(z['events']) if a.startswith('chi21:')),None)
        if not tag: continue
        u=rows[n-1]
        assert u['daimon_contact']=='32' and int(u['distance'])<=70
        assert int(u['daimon_act']) in range(26,39)
        assert u['chizuru_act']==('181' if tag=='stump' else '169')
        d,p=(142,426) if tag=='stump' else (155,424)
        grip=next((j for j in range(n,min(n+36,len(rows))) if
            (int(rows[j]['daimon_act']),int(rows[j]['chizuru_act']))==(d,p)),None)
        dmg=None
        if grip is not None:
            for j in range(grip,min(n+86,len(rows))):
                if int(rows[j]['chizuru_hp']) < int(rows[j-1]['chizuru_hp']):
                    dmg=j
                    break
                if int(rows[j]['daimon_act'])!=d:break
        taken=int(u['daimon_hp'])-int(rows[dmg if dmg else min(n+80,len(rows)-1)]['daimon_hp'])
        triggers.append(dict(round=i,send=n+1,move=tag,gap=int(u['distance']),enemy_act=int(u['chizuru_act']),
                         video_frame=int(z['video_frame']),grip=grip+1 if grip is not None else 0,
                         hit=dmg+1 if dmg is not None else 0,damage=int(rows[dmg-1]['chizuru_hp'])-int(rows[dmg]['chizuru_hp']) if dmg else 0,
                         lost=taken,clean=int(dmg is not None and taken==0)))
    return triggers

def compare(records,frames):
    table=[];offset=0;punishes=[]
    ref={i:list(group) for i,group in groupby(read(old,'frames.csv'),lambda r:int(r['round']))}
    for i,group in groupby(frames,lambda r:int(r['round'])):
        if i>len(records):break
        rows=list(group);result=records[i-1]
        idx=30+102*(i-1)
        meta=json.loads((here.parent/'runs'/f'{idx:04}.json').read_bytes())
        assert i==len(table)+1==result['game'] and result['daimon_seed']==meta['seed']==169999+i
        assert meta['side']==0 and meta['cpu']==15 and meta['ex']==0
        assert (series/f'{149+i}.state').is_file()
        assert len(rows)==result['frames']
        attempts=audit(rows,i)
        punishes.extend(attempts)
        same=attempts[0]['send']-1 if attempts else len(rows)
        if not attempts:assert len(rows)==len(ref[i])
        for f,z in enumerate(rows,1):
            assert int(z['video_frame'])==offset+f and int(z['frame'])==f
            assert z['cpu_external_pad']=='0' and z['cpu_form']=='0'
            if f<=same:
                for key in 'daimon_pad daimon_hp chizuru_hp daimon_act chizuru_act daimon_x chizuru_x'.split():
                    assert z[key]==ref[i][f-1][key],(i,f,key)
        hp1,hp2=result['daimon'],result['chizuru']
        assert (hp1,hp2)==(int(rows[-1]['daimon_hp']),int(rows[-1]['chizuru_hp']))
        table.append(dict(round=i,opening=idx,seed=result['daimon_seed'],first_frame=offset+1,frames=len(rows),
          end_frame=offset+len(rows),old=meta['outcome'],outcome='W' if hp1>hp2 else 'L' if hp2>hp1 else 'D',
          end_type='TIME' if min(hp1,hp2)>0 else 'KO',daimon_hp=hp1,chizuru_hp=hp2,
          prefix=same,sent=len(attempts),clean=sum(x['clean'] for x in attempts),
          damage=sum(x['damage'] for x in attempts),special_far=result['special_calls'],observations=result['observed']))
        offset+=len(rows)+60
    assert len(table)==len(records)
    return table,offset,punishes

def main():
    records=json.loads((series/'results.json').read_bytes())
    assert len(records)==10
    with (series/'frames.csv').open(encoding='utf8') as f:
        frames=list(csv.DictReader(f))
    table,n,punishes=compare(records,frames)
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
    meta=[';FFMETADATA1','title=KOF 98｜大門 v2.1 神樂確反試打｜Level 8 十局']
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
    for t in punishes:
        at=stamps[t['video_frame']-1]
        t.update(time=tc(at),pts_ms=round(1000*at))
    if punishes:csvfile('punishes.csv',punishes)
    before=sum(z['old']=='W' for z in table)
    flips='、'.join(f"第 {z['round']} 局 {z['old']}→{z['outcome']}" for z in table if z['old']!=z['outcome']) or '無'
    text=['# 大門 v2.1 神樂確反試打｜Level 8 十局','',
          f"[播放完整對戰]({final.name}) · [逐局結果](rounds.csv) · [防後出手](punishes.csv) · [逐幀紀錄](frames.csv)",'',
          f"大門 {score['W']} 勝、{score['L']} 敗、{score['D']} 和。相同開局的原版大門為 {before} 勝。勝負改變的場次為 {flips}。W 代表大門贏，L 代表神樂贏。",'',
          '大門在 1P，神樂千鶴由 Level 8 電腦控制。沿用上次的十個開局與大門種子 170000–170009，每局重新決策。已核對開局 RAM、第一次反擊前雙方逐幀位置、HP、動作碼及大門按鍵，神樂全程無外部按鍵。這批開局也用於開發反擊時機，只能用來檢查改動。','',
          '|局|起點|原版|試打|大門 HP|神樂 HP|抓住且扣血／送鍵|','|---:|---:|---|---|---:|---:|---:|']
    for z in table:
        text.append('|{round}|{time}|{old}|{outcome}|{daimon_hp}|{chizuru_hp}|{clean}/{sent}|'.format(**z))
    text.extend(['','## 防後反擊','',
          '大門仍在地面格擋，接觸旗標為 32 且距離不超過 70 時，防住 ACT 179 後看到 181 即輸入切株返，防住 ACT 169 後第 21 幀輸入天地返。只有抓投雙方動作碼配對、同一動作內神樂實際掉血且大門未挨打才列成功。下表時間為送鍵時刻，F 為局內幀號。',''])
    for move,name in names.items():
        a1=[x for x in punishes if x['move']==move]
        text.append(f"- {name}送鍵 {len(a1)} 次，成功 {sum(x['clean'] for x in a1)} 次，共扣 {sum(x['damage'] for x in a1)} HP。")
    text.extend(['','|局|影片|出手|距離|送鍵 F|抓到 F|扣血 F|神樂損血|','|---:|---:|---|---:|---:|---:|---:|---:|'])
    for x in punishes:
        text.append('|{round}|{time}|{name}|{gap}|{send}|{grip}|{hit}|{damage}|'.format(name=names[x['move']],**x))
    text.extend(['',f"影片長 {tc(dur)}，含 10 個章節，雙聲道及逐局聲音已核對。對戰 {len(frames):,} 幀，每局另錄 60 幀收尾。逐幀檔的 video_frame 從 1 起算。",'',
          '這是獨立試打版，未修改原 v2.1、PPO 權重或收益矩陣。'])
    (series/'summary.md').write_text('\n'.join(text)+'\n',encoding='utf8')
    print(text[4],tc(dur),n)
    print([(x['round'],x['time'],x['move'],x['send'],x['damage']) for x in punishes])
if __name__=='__main__':
    if '--partial' in sys.argv:
        records=json.loads((series/'results.json').read_bytes())
        rows=read(series,'frames.csv')
        table,n,p=compare(records,rows[:sum(z['frames'] for z in records)])
        print('rounds',len(records),Counter(z['outcome'] for z in table),'sent',Counter(x['move'] for x in p),'clean',Counter(x['move'] for x in p if x['clean']))
        print('recent',[(x['round'],x['send'],x['move'],x['grip'],x['damage']) for x in p[-3:]])
    else:main()
