"""Read-only match analytics. HP model is identical to meter_hud.prob away from KO."""
from collections import deque, defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path
import argparse
import csv
import json
import math
import subprocess
from turning_points import publish
from guard_audit import read_blocks

BETA = 0.030434103856675585
WINDOW = 180
DROP = 10.0
NAMES = dict(daimon='大門', iori='八神', chizuru='神樂', kyo='草薙京', clark='克拉克')
MOVES = dict(poke='站 C',reflect='玉響',kick='站 D',throw='普通投',tenchi='天地返',
             jc_low_half='跳 C 接下 C 祝詞',low_guard='蹲防',stand_guard='站防',
             gap_waveC='重闇拂',gap_hopC='前跳 C',jab='下 A',jump_C='跳 C',
             low_seal='下段接零技',quick='下 C 接玉響',dash='前衝',walk='前進')
ROSTER = Path(__file__).resolve().parents[2]/'experiments/daimon_meter_cross/ppo10_v1/v1_5/roster.csv'


def estimate(hp, foe):
    return 1 / (1 + math.exp(-BETA * (hp-foe)))


def display(raw, hp, foe, end):
    return float(hp > foe) if end and hp != foe else .5 if end else raw


def timestamp(seconds):
    if seconds is None:
        return ''
    mins, ms = divmod(round(seconds*1000),60000)
    return f'{mins:02d}:{ms/1000:06.3f}'


def times(movie):
    # Encoders using -itsscale and B frames invalidate a simple frame / 60.
    raw = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','packet=pts_time','-of','csv=p=0',str(movie)])
    return sorted(float(s.split(b',')[0]) for s in raw.splitlines() if s.strip())


@dataclass(frozen=True)
class Point:
    role: str
    opponent: str
    game: int
    f: int
    video: int
    time: str
    hp: int
    foe: int
    act: int
    other: int
    action: str
    pad: str
    gap: str
    raw: float
    shown: float
    terminal: bool
    source: str = 'hp_logistic'


class Peaks:
    """Latest flat maximum, computed causally in a rolling window."""
    def __init__(self, window=WINDOW):
        self.window = window
        self.q = deque()

    def push(self, f, value):
        while self.q and self.q[0][0] < f-self.window:
            self.q.popleft()
        while self.q and self.q[-1][1] <= value:
            self.q.pop()
        self.q.append((f,value))
        return self.q[0][0], (self.q[0][1]-value)*100


def find_drops(points, window=WINDOW, threshold=DROP):
    """One contiguous round. Keep the largest event in each overlapping fall."""
    peaks = Peaks(window)
    candidates = []
    for j,p in enumerate(points):
        if j and p.f != points[j-1].f+1:
            raise ValueError(f'non-contiguous round {p.game} at F{p.f}')
        if j and (p.game,p.role) != (points[0].game,points[0].role):
            raise ValueError('mixed rounds or fighters')
        start, diff = peaks.push(p.f,p.raw)
        if diff >= threshold and j and p.raw < points[j-1].raw:
            candidates.append((diff,start-points[0].f,j))
    accepted = []
    for diff, i, j in sorted(candidates,key=lambda x:(-x[0],x[2])):
        if any(i < b and a < j for _,a,b in accepted):
            continue
        accepted.append((diff,i,j))
    return accepted


def missed(points):
    """Review candidates, never a claim that a route is guaranteed."""
    for j,p in enumerate(points):
        if not j or p.role!='iori' or p.act!=183 or p.foe>=points[j-1].foe:
            continue
        follow = points[j+1:j+46]
        if len(follow)<45 or any(k.foe<p.foe or k.hp<p.hp for k in follow):
            continue
        landing = next((q for q in follow if q.act==184 and q.gap and int(q.gap)<=52),None)
        if landing and not any(int(q.pad or 0)&2 for q in follow if landing.f<=q.f<=landing.f+8):
            yield dict(game=p.game,hit_f=p.f,hit_video=p.video,time=p.time,landing_f=landing.f,
                       landing_gap=landing.gap,act=p.act,foe=p.foe,reason='百合折扣血，近距落地後 9 幀未按 C，45 幀內未追加傷害')


def read_json(path):
    return json.loads(path.read_bytes()) if path.exists() else []


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as src:
        yield from csv.DictReader(src)


def load(source, movie=None, series=None):
    source = Path(source)
    if source.is_file():
        files = [source]
        source = source.parent
    elif (source/'frames.csv').exists():
        files = [source/'frames.csv']
    else:
        files = sorted(p for p in source.glob('round-*.csv') if p.stem.split('-',1)[1].isdigit()) or sorted(source.glob('match_*.csv'))
    if not files:
        raise FileNotFoundError(f'No frame logs under {source}')
    if files[0].name.startswith('match_'):
        sessions = {file:next(rows(file),{}).get('series') for file in files}
        if series is None:
            series = max(s for s in sessions.values() if s)
        files = [file for file in files if sessions[file]==series]
        if not files:
            raise ValueError(f'No logs for {series}')
    if movie is None and files[0].name=='frames.csv':
        opts = [p for p in source.glob('*.mp4') if p.name!='video.mp4' and 'chapter' not in p.name.lower()]
        if len(opts)==1:
            movie=opts[0]
        elif len(opts)>1:
            raise ValueError('Multiple videos, supply --movie')
    pts = times(movie) if movie else []
    result = {}
    for x in read_json(source/'results.json'):
        if isinstance(x,list):
            x=dict(game=x[0],frames=x[1])
        result[int(x.get('game',x.get('round')))]=x
    with ROSTER.open(encoding='utf-8-sig') as src:
        roster = [r[1] for r in list(csv.reader(src))[1:]]
    data=defaultdict(list)
    for file in files:
        for z in rows(file):
            if 'round_frame' in z and not int(z['round_frame']):
                continue
            game = int(z.get('round') or z.get('game') or file.stem.split('-')[-1])
            info = result.get(game,{})
            f = int(z.get('round_frame') or z['frame'])
            if not game or (info.get('frames') and f>info['frames']):
                continue
            v = int(z.get('video_frame',0))
            if 'opp_hp' in z:
                v = int(z['frame'])
                pairs=[('chizuru','cpu','hp','opp_hp','my_act','opp_act','action','p1')]
            elif 'daimon_hp' in z and 'iori_hp' in z:
                # The exhibition has unlogged inter-round holds. Never concatenate rounds.
                if 'video_first' in info:
                    v=info['video_first']+f-1
                elif pts:
                    # An interrupted recording may lack an offset for its unfinished round.
                    continue
                pairs=[('daimon','iori','daimon_hp','iori_hp','daimon_act','iori_act','daimon_action','daimon_pad'),
                       ('iori','daimon','iori_hp','daimon_hp','iori_act','daimon_act','rule','iori_pad')]
            elif 'daimon_hp' in z:
                rival=next(k for k in ('kyo','cpu','chizuru','clark','iori') if k+'_hp' in z)
                pairs=[('daimon',rival,'daimon_hp',rival+'_hp','daimon_act',rival+'_act','action',
                        'daimon_pad' if 'daimon_pad' in z else 'pad')]
            elif 'iori_hp' in z and 'kyo_hp' in z:
                pairs=[('iori','kyo','iori_hp','kyo_hp','iori_act','kyo_act','action_note','iori_pad')]
            else:
                raise ValueError(f'Unknown schema {file}')
            if pts and not (1<=v<=len(pts)):
                raise ValueError(f'Video offset unknown or out of range for R{game} F{f}')
            time=timestamp(pts[v-1]) if v and pts else ''
            for role,opp,h,k,a,b,name,key in pairs:
                hp,foe=int(z[h]),int(z[k])
                if min(hp,foe)<0 or max(hp,foe)>104:
                    raise ValueError(f'Invalid HP in R{game} F{f}')
                group=data[role,game]
                if group and group[-1].f==f and 'round_frame' in z:
                    continue  # AES results hold the final round frame.
                end = bool(not min(hp,foe) or z.get('terminal')=='1' or
                          (info and (v==info.get('end') or f==info.get('frames'))))
                raw,method=estimate(hp,foe),'hp_logistic'
                if role=='iori' and z.get('base_win_prob'):
                    raw,method=float(z['base_win_prob']),'logged_contact'
                if not 0<=raw<=1:
                    raise ValueError(f'Invalid probability in R{game} F{f}')
                rival = roster[int(z['cpu'])] if opp=='cpu' else NAMES[opp]
                gap = z.get('gap',z.get('distance',''))
                if not gap and 'kyo_x' in z:
                    gap = str(abs(int(z['kyo_x'])-int(z[role+'_x'])))
                group.append(Point(role,rival,game,f,v,time,hp,foe,int(z[a]),int(z[b]),z.get(name,''),
                                   z.get(key,''),gap,raw,display(raw,hp,foe,end),end,method))
    if not data:
        raise ValueError('No active frames')
    return data,movie


def write(path,fields,items):
    with path.open('x',newline='',encoding='utf-8-sig') as out:
        writer=csv.DictWriter(out,fieldnames=fields)
        writer.writeheader()
        writer.writerows(items)


def describe(p):
    return f'{MOVES.get(p.action,p.action) or "依 ACT"} ({p.act}/{p.other})'


def report(source, out=None, movie=None, window=WINDOW, threshold=DROP, series=None, audit=None):
    if window<=0 or threshold<=0:
        raise ValueError('Window and threshold must be positive')
    data,movie = load(source, movie, series)
    out=Path(out or Path(source)/'winrate')
    out.mkdir(parents=True,exist_ok=False)
    lines=['# 勝率驟降回看','','[先看逆轉和決勝關鍵](turning_points.html) · [逐局摘要](turning_points.md)','',
        f'各局獨立計算。在 {window} 幀內，從最近高點下降至少 {threshold:g} 個百分點就列入。重疊區間保留最大跌幅，時間碼對準第一個下降幀，回看建議從前一秒開始。','',
        'F 為局內幀，影片幀從 1 起算。動作括號依序為自己和對方 ACT。結算顯示的勝負不納入跌幅。','']
    if movie:
        lines += [f'[原始影片]({Path(movie).resolve().as_uri()})　影片時間依實際影格顯示時間計算。','']
    else:
        lines += ['本次只有對戰紀錄，未推算影片時間。','']
    all_events=[]
    candidates=[]
    for (who,game),seq in data.items():
        candidates.extend(missed(seq))
        for drop,i,j in find_drops(seq,window,threshold):
            a,b,hit=seq[i],seq[j],seq[i+1]
            pre=seq[max(0,i+1-60)]
            after=seq[min(len(seq)-1,j+30)]
            changes=[q for k,q in enumerate(seq[i+1:j+1],i+1) if q.hp<seq[k-1].hp]
            all_events.append(dict(role=who,game=game,opponent=a.opponent,drop_pp=round(drop,5),
                peak_f=a.f,first_f=hit.f,trough_f=b.f,first_video=hit.video,peak_video=a.video,trough_video=b.video,
                seek=pre.time,time=hit.time,trough_time=b.time,peak_pct=round(100*a.raw,4),trough_pct=round(100*b.raw,4),
                hp_start=a.hp,hp_end=b.hp,opp_start=a.foe,opp_end=b.foe,gap=hit.gap,
                before=describe(a),impact=describe(hit),end=describe(b),after=describe(after),
                damage_frames=' '.join(f'F{q.f}({q.act}/{q.other})' for q in changes)))
    all_events.sort(key=lambda r:(r['role'],-r['drop_pp']))
    for role in sorted({k[0] for k in data}):
        events=[r for r in all_events if r['role']==role]
        sample=next(seq[0] for (w,_),seq in data.items() if w==role)
        method=('沿用當時紀錄的 contact.pt 估計值。' if sample.source=='logged_contact' else
                '沿用大門面板的血差 Logistic 估計。等血為 50%，不反映位置、氣量或出招成功率。')
        lines += [f'## {NAMES[role]}　{len(events)} 段','',method,'',
            '|局／對手|回看起點|首跌時間|局內首跌 → 低點|預估勝率|跌幅 pp|HP|首跌 → 低點動作（己／敵）|',
            '|---|---|---|---|---|---:|---|---|']
        for r in events:
            lines.append('|{game}／{opponent}|{seek}|{time}|F{first_f} → F{trough_f}|{peak_pct:.1f}% → {trough_pct:.1f}%|{drop_pp:.2f}|{hp_start} → {hp_end}|{impact} → {end}|'.format(**r))
        if not events:
            lines.append('|未達門檻||||||||')
        lines.append('')
    if candidates:
        lines += ['## 八神百合折漏接候選','',
            '這些機會可能出現在勝率上升時，另外列出，仍需用分岔確認。','']
        for c in candidates:
            lines.append('- 第 {game} 局 {time}　F{hit_f} 命中，F{landing_f} 落地距離 {landing_gap}。'.format(**c))
    write(out/'winrate.csv',list(Point.__annotations__),(asdict(p) for seq in data.values() for p in seq))
    write(out/'drops.csv','role game opponent drop_pp peak_f first_f trough_f first_video peak_video trough_video seek time trough_time peak_pct trough_pct hp_start hp_end opp_start opp_end gap before impact end after damage_frames'.split(),all_events)
    write(out/'missed.csv','game hit_f hit_video time landing_f landing_gap act foe reason'.split(),candidates)
    (out/'drops.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    publish(data,movie,out,NAMES,window,read_blocks(source,audit))
    print('REVIEW',out, 'rounds',len(data),'frames',sum(map(len,data.values())),'drops',len(all_events),'candidates',len(candidates),flush=True)
    return out


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('source',type=Path)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--movie',type=Path)
    cli.add_argument('--window',type=int,default=WINDOW)
    cli.add_argument('--threshold',type=float,default=DROP)
    cli.add_argument('--series')
    cli.add_argument('--audit',type=Path,help='Directory produced by guard_audit.py for this Chizuru run')
    args=cli.parse_args()
    if not args.out and args.source.is_file():
        args.out=args.source.with_suffix('.review')
    report(**vars(args))
