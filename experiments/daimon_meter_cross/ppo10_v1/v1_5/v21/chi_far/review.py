"""Validate actual video frames and inputs. No scripted replay data is supplied to the live agent."""
import sys, csv, json, ast, itertools, hashlib
from pathlib import Path
from collections import Counter
B=Path(__file__).resolve().parent
D=(B.parent/'show'/sys.argv[1]).resolve()
assert D.parent==B.parent/'show' and D.name.startswith('far21-')
before=D.parent/'counter21-20261227-042004'
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(name,items):
    with (D/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
def games(folder,n):
    rows=read(folder/'frames.csv')
    return {i:list(g) for i,g in itertools.groupby(rows[:n],lambda z:int(z['round']))}
def outcome(h,k):return 'W' if h>k else 'L' if h<k else 'D'
def analyze(rs,old,info):
    i=info['game'];events=[];shots=[]
    for j,z in enumerate(rs,1):
        assert int(z['frame'])==j and z['cpu_external_pad']==z['cpu_form']=='0'
        for tag in ast.literal_eval(z['events']):
            if tag.startswith('farx:'):events.append((j,tag))
    picks=[(f,t) for f,t in events if ':pick:' in t]
    prefix=picks[0][0]-1 if picks else len(rs)
    if not picks:assert len(rs)==len(old)
    assert len(old)>=prefix
    for j in range(prefix):
        for field in 'daimon_pad daimon_act chizuru_act daimon_x chizuru_x daimon_hp chizuru_hp'.split():
            assert rs[j][field]==old[j][field],(i,j+1,field)
    for f,t in picks:
        _,_,p,arm,initial,gap,n,lam,risk=t.split(':')
        assert arm=='stump' and int(rs[f-2]['distance'])==int(gap)
        assert int(rs[f-1]['fx_act'])==int(p) and float(rs[f-1]['fx_p_stump'])==1
        assert float(risk)<=.04000001 and abs(float(rs[f-1]['fx_lambda'])-float(lam))<1e-6
        first=f-{'99':1,'108':9,'170':5}[p]
        assert int(rs[first-1]['distance'])==int(initial)
        assert all(x['chizuru_act']==p for x in rs[first-1:f-1])
        stop=next((v for v,k in events if v>f and k=='farx:release'),len(rs)+1)
        def found(fn):
            return next((a for a in range(f,min(stop,len(rs)+1)) if fn(rs[a-1],rs[a-2])),0)
        def damage(a):
            return int(rs[a-2]['chizuru_hp'])-int(rs[a-1]['chizuru_hp']) if a else 0
        grip=found(lambda z,y:z['daimon_act']=='142' and z['chizuru_act']=='426')
        strike=found(lambda z,y:z['daimon_act']=='142' and int(z['chizuru_hp'])<int(y['chizuru_hp']))
        anchor=found(lambda z,y:z['chizuru_act']=='315')
        q=next((v for v,k in events if f<v<stop and k=='farx:quake'),0)
        qhit=found(lambda z,y:z['daimon_act']=='128' and int(z['chizuru_hp'])<int(y['chizuru_hp']))
        if q:
            assert strike and anchor and q-anchor==42
            right=int(rs[q-2]['daimon_x'])<int(rs[q-2]['chizuru_x'])
            assert int(rs[q-1]['daimon_pad'])==(128 if right else 64)
        assert not strike or grip
        assert not qhit or q
        shots.append(dict(round=i,act=p,seen=first,initial_gap=initial,send=f,send_gap=gap,video_frame=rs[f-1]['video_frame'],
            grip=grip,stump=strike,damage=damage(strike),stump_ko=int(bool(strike and rs[strike-1]['chizuru_hp']=='0')),
            anchor=anchor,quake=q,hit=qhit,extra=damage(qhit),lost=int(rs[f-2]['daimon_hp'])-int(rs[min(stop-2,len(rs)-1)]['daimon_hp']),
            observations=n,lam=lam,**{k:rs[f-1][k] for k in rs[f-1] if k.startswith(('fx_q_','fx_p_'))}))
    obs=[(f,t) for f,t in events if ':obs:' in t]
    assert len(obs)==int(rs[-1]['fx_count'])
    assert (int(rs[-1]['daimon_hp']),int(rs[-1]['chizuru_hp']))==(info['daimon'],info['chizuru'])
    row=dict(round=i,seed=info['daimon_seed'],frames=len(rs),old=outcome(int(old[-1]['daimon_hp']),int(old[-1]['chizuru_hp'])),
             result=outcome(info['daimon'],info['chizuru']),hp=info['daimon'],opp=info['chizuru'],unchanged_prefix=prefix,
             picks=len(shots),stump=sum(t['damage']>0 for t in shots),quake=sum(t['extra']>0 for t in shots),
             obs=len(obs),censor=sum(t.startswith('farx:censor:') for _,t in events))
    return row,shots,[dict(round=i,frame=f,event=t) for f,t in events]

def main():
    info=json.loads((D/'results.json').read_bytes())
    baseline=games(before,999999)
    g=games(D,sum(r['frames'] for r in info))
    table=[];shots=[];events=[];first=1
    assert len(g)==len(info)
    for i,rec in enumerate(info,1):
        assert rec['game']==i and rec['daimon_seed']==i+169999
        assert int(g[i][0]['video_frame'])==first
        assert len(g[i])==rec['frames']
        first+=rec['frames']+60
        row,forks,ev=analyze(g[i],baseline[i],rec)
        table.append(row);shots.extend(forks);events.extend(ev)
    print('through',len(info),Counter(z['result'] for z in table),'obs',sum(z['obs'] for z in table),'last',table[-1])
    print('picks',len(shots),'landed',sum(z['damage']>0 for z in shots),'quake',sum(z['extra']>0 for z in shots))
    for z in shots[-2:]:print('recent',*[z[k] for k in 'round act send grip damage quake hit extra lost lam'.split()])
    if '--partial' in sys.argv:return
    assert len(info)==10
    pts={int(z['video_frame']):z for z in read(D/'frame_pts.csv')}
    assert len(pts)==first-1
    for z in table:z['time']=pts[int(g[z['round']][0]['video_frame'])]['time']
    for z in shots:
        point=pts[int(z['video_frame'])]
        z.update(time=point['time'],pts_ms=point['pts_ms'])
    write('rounds.csv',table)
    if shots:write('punishes.csv',shots)
    write('events.csv',events)
    report(table,shots,events)

def report(table,shots,events):
    w=sum(t['result']=='W' for t in table)
    losses=sum(t['result']=='L' for t in table)
    flips='、'.join(f"第 {t['round']} 局 {t['old']}→{t['result']}" for t in table if t['result']!=t['old']) or '無'
    s=sum(t['damage']>0 for t in shots)
    ko=sum(t['stump_ko'] for t in shots)
    q=sum(t['extra']>0 for t in shots)
    amt=sum(t['damage']+t['extra'] for t in shots)
    obs=Counter(t['event'].split(':')[3] for t in events if ':obs:' in t['event'])
    n=sum(obs.values()); nc=sum(z['censor'] for z in table)
    lines=['# 大門對 Level 8 神樂千鶴｜遠距離切株返接地雷震','',
        '[播放有聲十局](Daimon-far21-vs-Chizuru-L8-10-chapters.mp4) · [結果](rounds.csv) · [反擊時間](punishes.csv) · [逐幀資料](frames.csv) · [決策事件](events.csv)','',
        f"大門 {w} 勝 {losses} 敗 {10-w-losses} 和。前一版近身確反 7 勝 3 敗。相較上一版，勝負改變的場次為 {flips}。W、L、D 依序代表大門贏、輸、平手。",'',
        f"大門遠距離出手 {len(shots)} 次，切株返實際扣血 {s} 次，直接 KO {ko} 次。其餘 {s-ko} 次有 {q} 次地雷震追加扣血。合計對神樂造成 {amt} HP 傷害。這裡分開計算投技與倒地追加。",'',
        '採前一版同樣的 10 個開局與種子 170000–170009，1P 大門對 2P 原生 CPU。開局 RAM 已核對，神樂外部按鍵全程為 0，各局第一次新決策前的按鍵、動作、HP、座標均與前版比對。這批局面曾用於調整時機，這次只作配對回歸。','',
        '|局|時間|前一版|本次|大門 HP|神樂 HP|遠切送鍵|摔中|震中|貝氏觀測|','|---:|---|---|---|---:|---:|---:|---:|---:|---:|']
    lines.extend('|{round}|{time}|{old}|{result}|{hp}|{opp}|{picks}|{stump}|{quake}|{obs}|'.format(**t) for t in table)
    lines.extend(['','## 實際反擊時機','',
        '時間為開始送鍵，F 是局內幀數。切株返需有 ACT 142／426 配對與神樂扣血，地雷震需有 ACT 128 及神樂再扣血。每次送震均核對首次 ACT 315 後第 42 幀與當下朝向。0 表示未發生。','',
        '|局|時間|神樂 ACT|初距|送鍵 F|摔傷 F|損血|震送鍵 F|震傷 F|損血|判斷前觀測 N|','|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
    lines.extend('|{round}|{time}|{act}|{initial_gap}|{send}|{stump}|{damage}|{quake}|{hit}|{extra}|{observations}|'.format(**t) for t in shots)
    lines+=['','## 局部矩陣與貝氏更新','',
        '[收益矩陣](../../chi_far/matrix.csv) · [原始分岔](../../chi_far/branches.csv) · [獨立稽核](../../chi_far/matrix_check.md) · [試打入口](../../chi_far/film.py)','',
        '使用另外兩個開局參數 110、122，雙側共 44 個合格狀態，每狀態測四個大門行動與神樂四種後續，計 704 次分岔。出手間距、延遲與神樂動作均須符合，排除大門 ACT 45–47、受傷、凍結或已有連段承諾。四列為續防、前 AB、站 D、切株返接地雷震，四欄為下段、進攻、跳入與等待。按 180 幀內淨傷害除以 104 加 0.5 並截至 [0,1]，這項數字不等於勝率。','',
        '|神樂動作|初距|看到後開始輸入|狀態數|最低欄平均收益|納許切株返配比|','|---|---|---|---:|---:|---:|']
    data=json.loads((B/'game.json').read_bytes())
    for p,title in [('99','遠站 C（99）|115–130|F+1'),('108','站 D（108）|140–160|F+9'),('170','236C 起手（170）|100–165|F+5')]:
        z=data['tables'][p];lines.append(f"|{title}|{z['samples']}|{z['floor']:.5f}|{z['pi'][-1]:.1%}|")
    lines+=['',f"每局重設，依這三種神樂起手分開學習後續動作，包含其他距離的觀測。共 {n} 次有效更新，下段 {obs['low']}、進攻 {obs['pressure']}、跳入 {obs['jump']}、等待 {obs['wait']}。另 {nc} 次因受創或受制而無法判定，僅折扣歷史。先驗 0.5、折扣 0.85、平滑常數 4、λ 上限 0.45、單欄風險上限 0.04。三張表的切株返接震均嚴格支配其他列，後驗改變仍選同一招。",'',
        '維持近身防後切株返與天地返，沿用 v2.1 既有中立與起身控制器。這次只重算神樂指定窗口的反擊矩陣，沒有重訓 PPO。']
    (D/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
if __name__=='__main__':main()
