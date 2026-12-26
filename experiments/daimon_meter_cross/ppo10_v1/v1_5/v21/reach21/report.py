"""Summarize only complete, verified data from the recorded fights and the reserve prefixes."""
from pathlib import Path
import csv,collections,itertools,gzip,hashlib
base=Path(__file__).resolve().parent
def read(name):
    with (base/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return [{k:int(v) if v and v.lstrip('-').isdigit() else v for k,v in r.items()} for r in csv.DictReader(f)]
a=read('replay');b=read('defend');events=read('events')
hold=read('holdout');quake=read('quake');ck=read('checked')
zone=read('range');controlled=read('controlled')
assert len(ck)==40 and len(a)==2144 and len(events)==145
assert [z['lag'] for z in ck]==list(range(160,200))
rep=collections.defaultdict(dict)
for z in b:rep[(z['game'],z['start'],z['hold'])][z['reply']]=z['clean']
assert len(rep)==sum(z['clean'] for z in a)
assert all(len(t)==4 for t in rep.values())
def strict(z):return z['clean'] and all(rep[(z['game'],z['start'],z['hold'])].values())
def subset(act,lo,hi,dt):
    return [r for r in a if r['act']==act and r['gap']>70 and not r['already_guard'] and r['age']==dt and r['hold']==2 and lo<=r['first_gap']<=hi]
def cases(q):return len(set(z['sha'] for z in q))
by=collections.defaultdict(dict);follow=collections.defaultdict(dict)
for z in hold:by[z['sha']][z['reply']]=z
for z in quake:follow[z['sha']][z['defense']]=z
assert all(len(d)==5 for d in by.values()) and all(len(d)==3 for d in follow.values())
assert all(d['cpu']['clean'] for sha,d in by.items() if sha in follow)
cpu=[d['cpu'] for d in by.values()]
miss=[z for z in cpu if z['clean'] and z['sha'] not in follow]
for z in miss:
    with gzip.open(base.parent/'runs'/f"{z['opening']:04d}.csv.gz",'rt') as f:
        row=next(s for s in csv.DictReader(f) if int(s['frame'])==z['send']-1)
        assert int(row['opp'])==z['damage'],z
def wins(w):return sum(z['clean'] for z in w)
def allwin(w):return sum(all(v['clean'] for v in by[z['sha']].values()) for z in w)
def qwin(z):return z['damage']>0 and z['d_act']==128 and z['loss']==0
assert len(zone)==47*4 and max(z['gap'] for z in zone if z['clean'])==122
assert not any(z['clean'] for z in zone if z['reply']!='idle')
lines=['# 大門對神樂千鶴｜遠距離切株返','',
'在 FBNeo 上測試 1P 大門、2P 神樂。切株返可以打收招，也會被防住。建議優先保留遠站 D 的特定距離與時機，暫不放寬為所有遠距離動作。只做離線分岔，試打版及原 v2.1 均未修改。','',
'## 原十局與另外四十個開局','',
f"從最近十局逐幀重播，核對雙方 HP、ACT、X 和大門停頓、接觸旗標。共 {len(events)} 次指定動作起點，按 4 幀間隔及兩種指令速度分岔 {len(a):,} 次。原生 CPU 成功的分岔另跑 {len(b):,} 次腳本回應。同一出招只在下表計一次。據此固定三條候選條件，再用舊版另 40 個開局驗證。",'',
f"驗證組為 v2.1 存檔 lag 160–199，共 {sum(z['frames'] for z in ck):,} 幀。核對開局與回放雜湊，所有原局逐幀按鍵重播後 HP、ACT、X 一致。每次試完恢復原局，沒有改打一整場。多個機會可來自同一局，次數不能換算為新增勝場。",'',
'|神樂起手|初見距離|看到 F 後開始輸入|原十局|另 40 開局原生 CPU|五種皆成功|原生分岔大門損血次數|',
'|---|---:|---:|---:|---:|---:|---:|']
for p,lo,hi,dt,name in [(99,115,130,0,'遠站 C（99）'),(108,140,160,8,'站 D（108）'),(170,100,165,4,'236C 起手（170）')]:
    t=subset(p,lo,hi,dt);w=[z for z in cpu if z['act']==p]
    lines.append(f'|{name}|{lo}–{hi}|F+{dt+1}|{wins(t)}/{len(t)}|{wins(w)}/{len(w)}|{allwin(w)}/{len(w)}|{sum(z["lost"]>0 for z in w)}|')
lines+=['','以上看初見 ACT 時的距離，出手時仍須超過 70、神樂尚在同一 ACT、大門處在允許的地面動作且沒有停頓或已格擋接觸。大門按當下方向送 41236C，每方向 2 幀，最後 C 共 4 幀。其他動作與時點僅探索。神樂招式按手動輸入確認的 ACT 分組，無法從 ACT 唯一反推 CPU 按鍵。','',
'成功條件為大門 ACT 142、神樂 ACT 426 配對後，摔技實際扣血且大門未損血。五種分岔為原生 CPU、改 2P 持續站防、蹲防、按上、連按 AB。這些都是在神樂出招後才改按鍵。失敗時檢查到第 50 幀，含削血，並未涵蓋所有取消或後續反擊。','',
'## 能否接地雷震','']
w=[z for z in cpu if z['act']==108 and z['clean']]
q=[follow[z['sha']] for z in w if z['sha'] in follow]
lines += [f"遠站 D 組切株返成功 {len(w)} 次，直接 KO {len(w)-len(q)} 次。其餘 {len(q)} 次從神樂首次 ACT 315 起算，第 42 幀重新判斷朝向並開始 623A。在原生 CPU、蹲防與按上三種回應中，全都由地雷震再扣血的局面有 {sum(all(qwin(z) for z in d.values()) for d in q)}/{len(q)}。依實際命中 ACT 128 與扣血判斷。這是倒地追加測試，沒有用連擊計數器判為真連段。",'',
'## 距離與反例','',
'• 雙方先靜止，掃 47 個站位。神樂無輸入時，最快指令在距離 122 能打中，下一個測點 126 落空。持續站防、蹲防、按上各 47 次都沒有被摔，其中站防 25 次、蹲防 29 次出現格擋，其餘可能離開射程。對手前移或出招伸出受擊判定時，起手間距可以更遠。','',
'• 大門不能靠這招直接穿過所有上段。距離 89 同時開始輸入，對遠站 C 和站 D 大門都在 ACT 140 被打斷。沒有檢視碰撞框，無從斷定整段上半身無敵。','']
for p in (99,108):
    w=[z for z in a if z['act']==p and z['gap']>70 and z['age']==0 and z['own_act'] in (0,1,2,21,22,23,45,46,47) and z['hold']==2]
    lines.append(f"• 原十局 ACT {p} 在地面立回、距離超過 70 就從下一幀送同一組慢指令，{wins(w)}/{len(w)} 成功，{sum(z['lost']>0 for z in w)} 次大門損血。")
lines+=['','## 驗證組未成功案例','',
'|開局 ID|神樂 ACT|初見幀|送鍵幀|初距|送鍵距離|有進 ACT 140|大門損血|','|---|---:|---:|---:|---:|---:|---:|---:|']
for z in cpu:
    if not z['clean']:lines.append('|{opening}|{act}|{seen}|{send}|{first_gap}|{gap}|{casted}|{lost}|'.format(**z,casted='有' if z['cast'] else '無'))
lines+=['','[逐次分岔](holdout.csv) · [後續地雷震](quake.csv) · [開局核對](checked.csv) · [十局掃描](replay.csv) · [回應測試](defend.csv) · [距離測試](range.csv) · [固定指令](controlled.csv) · [指令與動作碼](mapping.csv)','',
'用 v21/run.ps1 分別執行 reach21/lab.py、control.py、replay.py、holdout.py，再執行 report.py。controlled.csv 需檢查 committed 欄才可作指定動作對照。']
bad=read('misses')
assert any(z['opening']==1050 and z['n']==53 and z['d']==155 and z['opp']==91 for z in bad)
assert any(z['opening']==4722 and z['n']==5 and z['hp']==0 and z['contact']==96 for z in bad)
lines.extend(['','### 兩個遠站 D 例外','',
    '- 開局 1050，F471 起搖。F483 實際進入天地返 ACT 155，F523 神樂 104 → 91。雖然反擊成功，仍不算進切株返。現有紀錄只能確認出招結果，無法直接讀取遊戲內部指令辨識器的選擇原因。',
    '- 開局 4722，F2369 起搖時大門仍在 ACT 46，剩 1 HP。F2373 尚未完成指令就被打到 0 HP。應把尚在移動或收招的 ACT 46 從候選範圍排除後再獨立驗證。',
    '', '[例外逐幀檢查](misses.csv)由 misses.py 重播 74 幀。地雷震看 quake.csv 的 d_act 欄，dmotion 是舊的 130–199 動作篩選，未涵蓋 ACT 128。'])
(base/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
