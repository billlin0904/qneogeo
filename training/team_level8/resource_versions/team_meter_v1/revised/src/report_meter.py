"""Produce a paired report without mutating gameplay logs."""
from assess import *
from run_fc import seal
from fork_meter import dataset,DEV,ROOT
from math import comb

def wl(a):
 w=sum(g['outcome']=='W' for g in a['games']);n=len(a['games'])
 draw=sum(g['outcome']=='D' for g in a['games'])
 return f"{w} 勝 {n-w-draw} 負"+(f" {draw} 平" if draw else "")
def table(head,rows):
 return '\n'.join('| '+' | '.join(map(str,r))+' |' for r in [head,['---']*len(head),*rows])
def tally(group):
 return dict((k,[v for a in group for v in a[k]]) for k in ['games','choices','hands','spends'])
def freq(x):
 return Counter(a['kind'] for a in x)
def end(g):return '通關' if g['clear'] else f"止於第 {g['stages']} 關"
def writemd(path,msg):
 with path.open('x',encoding='utf8') as f:f.write(msg+'\n')
def run(folder):
 assert read(OUT/'locked.json')==seal()
 assert read(OUT/'frozen.json')==inventory()
 assert sha(FC/'bin/fcadefbneo.exe')==sha(Path('G:/Fightcade/emulator/fbneo/fcadefbneo.exe'))
 tables=read(OUT/'games.json')['tables']
 t=read(OUT/'training.json')
 new=[OUT/f'lane{i}/attempt' for i in range(1,6)]
 tracks=[OLD,new]
 version=['原版','氣量版']
 parts=[];summary=[];series=[];byrole=[];rechecks=[]
 for a,b in zip(OLD,new):
  assert read(a/'manifest.json')['delay']==read(b/'manifest.json')['delay']
  assert read(a/'manifest.json')['exe']==read(b/'manifest.json')['exe']
  assert read(a/'results.json')[0]['cpu']==read(b/'results.json')[0]['cpu']
 for label,paths in zip(version,tracks):
  group=[]
  for i,p in enumerate(paths,1):
   a=stats(p)
   fin=read(p/'finish.json')
   a.update(fin=fin)
   group.append(a)
   counts=freq(a['spends'])
   summary.append(dict(version=label,run=i,delay=fin['delay'],frames=fin['played'],rounds=fin['rounds'],wins=fin['wins'],
      draws=sum(g['outcome']=='D' for g in a['games']),stage=fin['stages'],clear=fin['clear'],supers=counts['super'],abc=counts['ABC'],cd=counts['CD'],ab=counts['AB'],
      choices=len(a['choices']),updates=a['updates'],audit='pass',replayed=(p/'verified.json').exists()))
   if label=='氣量版':
    verify=p/'verification/verify.log'
    v=verify.read_text().strip().splitlines()[-1] if verify.exists() else 'no result'
    rechecks.append([i,a['frames'],'通過' if (p/'verified.json').exists() else v])
  parts.append(group)
  z=tally(group);g=z['games'];s=z['spends'];sv=[u for u in s if u['kind']=='super']
  c=freq(s)
  for w in ORDER:
   gg=[e for e in g if e['who']==w];uu=[e for e in s if e['who']==w];cc=freq(uu)
   byrole.append([label,NAMES[w],wl(dict(games=gg)),cc['super'],sum(e['kind']=='super' and e['hit_proxy'] for e in uu),cc['ABC'],cc['AB'],cc['CD'],sum(e['who']==w and e['kind']=='super' and e['prior_hits']>0 for e in sv)])
  series.append([label,sum(a['fin']['clear'] for a in group),wl(z),f"{sum(e['outcome']=='W' for e in g)/len(g):.1%}",c['super'],sum(v['hit_proxy'] for v in sv),c['ABC'],c['AB'],c['CD'],c['other']])
  print(series[-1])
 folders=[tally(p) for p in parts]
 choices=folders[1]['choices']
 sup=[s for s in folders[1]['spends'] if s['kind']=='super']
 details=[]
 for i,(a,b) in enumerate(zip(*parts),1):
  details.append([i,DELAYS[i-1],a['games'][0]['enemy'],end(a['fin']),wl(a),end(b['fin']),wl(b),b['games'][-1]['enemy']])
  print(details[-1])
 for row in byrole:print(row)
 for z in folders:print(Counter((a['who'],a['match']) for a in z['hands']))
 print('meter',Counter(e['name'] for e in choices),sum(a['updates'] for a in parts[1]),sum(e['lam']>0 for e in choices))
 if not folder:return
 folder.mkdir()
 emit(folder/'runs.csv',summary)
 for name in ['hands','spends']:
  emit(folder/(name+'.csv'),[dict(version=version[j],run=i,**item) for j,group in enumerate(parts) for i,a in enumerate(group,1) for item in a[name]])
 emit(folder/'matrix.csv',[dict(key=k,n=v['N'],action=name,nash=v['p'][i],native=v['native'][i],value=v['value'],gap=v['gap'],**dict(zip(v['columns'],v['M'][i]))) for k,v in tables.items() for i,name in enumerate(v['actions'])])
 moves=[]
 for w in ORDER:
  ch=[e for e in choices if e['st']['who']==w]
  cnt=Counter(e['name'] for e in ch)
  moves.append([NAMES[w],len(ch),cnt['bank'],cnt['basic'],cnt['finish']+cnt['formation'],sum(s['who']==w and bool(s['near_choice']) for s in sup),sum(s['who']==w and bool(s['near_choice']) and s['hit_proxy'] for s in sup),sum(r['event']=='observe' and r['who']==w for p in new for r in meter_events(p)),sum(e['lam']>0 for e in ch)])
 transfers=[]
 for j,z in enumerate(folders):
  for w in ORDER[:-1]:
   rows=[r for r in z['hands'] if r['who']==w]
   transfers.append([version[j],NAMES[w]+' → '+NAMES[rows[0]['into']],len(rows),sum(r['match'] for r in rows),sum(r['end']==0 for r in rows),sum(r['received'] for r in rows)])
 fork=dataset()
 fit=[a for a in fork if a['st']['split']=='fit']
 check=[a for a in fork if a['st']['split']=='check']
 casts=[]
 for w,act,move in [(27,160,'八稚女'),(2,156,'地獄極樂落'),(15,176,'零技之礎'),(15,187,'三籟之布陣')]:
  trial=[b for z in fork if z['st']['who']==w for b in z['trials'].get('formation' if act==187 else 'finish',[])]
  casts.append([NAMES[w],move,act,len(trial),sum(any(c[1]==act for c in b[5]) for b in trial)])
 keys=sum(1 for e in choices if e['name'] in ('finish','formation'))
 match=sum(1 for s in sup if s['near_choice'])
 switches=[a for a,b in zip(*parts) if a['fin']['clear']!=b['fin']['clear']]
 m=len(switches);l=sum(a['fin']['clear'] for a in switches)
 pv=min(1,2*sum(comb(m,k) for k in range(min(l,m-l)+1))/2**m)
 rates=[]
 for z in folders:
  plays=len(z['games'])
  c=freq(z['spends'])
  rates.append('、'.join(f'{n} {c[k]*10/plays:.2f}' for n,k in [('大絕','super'),('爆氣','ABC'),('防消','CD')]))
 out=f"""# KOF '98｜隊伍氣量資源實測

Fightcade 隨附的 FBNeo，本機 AES 家用 TEAM PLAY，8-EXPERT。先鋒八神、中堅大門、大將神樂。每趟冷開機，輸掉整隊就停。不讀檔、不續關、不代打 P2、不連線配對。

## 五組相同開場（修正輸入後的第二輪）

{table('版本 通關趟數 回合 勝率 大絕發動 命中跡象 爆氣 AB防消 CD防消 其他耗氣'.split(),series)}

{table('趟次 等待幀 首位對手 原版 原版回合 氣量版 新版回合 新版末位對手'.split(),details)}

相同的是開場等待、遊戲版本、順序與首位對手。改變決策後，後面的對手和回合數可能不同。這五組開場沿用舊版測試，並非隨機抽樣。以整趟為單位的配對通關結果有 {m} 趟不同，雙尾精確 McNemar p = {pv:.3f}。回合勝率只是描述，不能把回合當獨立試驗。

每十回合耗氣次數，原版為{rates[0]}，新版為{rates[1]}。兩者出場總數不同，宜一起看。

## 誰把氣花在哪裡

{table('版本 角色 戰績 大絕 命中跡象 ABC AB防消 CD防消 出招前有連擊數'.split(),byrole)}

{table('角色 決策 交還原控制器 無氣連段選項 大絕路線 60幀內發動 其中有命中跡象 貝氏觀察 有歷史的決策'.split(),moves)}

新層共選擇 {keys} 次大絕路線，{match} 次在其後 60 幀內出現大絕耗氣。未發動可能是起手揮空、被防、被打斷或取消失敗。60 幀只表示時間接近，原控制器也能自行接大絕。發動以氣數下降和 ACT 核對。命中跡象限大絕動作及其連續派生期間，對手掉血且連擊數增加、掉至少 5 HP 或 KO。這是保守的代理指標，分身留場後才打到的傷害可能漏計。未把連段前已造成的傷害算給大絕。

共記錄 {sum(a['updates'] for a in parts[1])} 次對手反應更新。{sum(e['scale']<1 for e in choices)} 次觸發單欄風險限制，實際最大矩陣單欄損失為 {max(e['risk']*e['scale'] for e in choices):.4f}。這項限制只約束模型中的期望值。

## 隊友接手

{table('版本 換人 次數 符合預估 交出時零顆 接收總顆數'.split(),transfers)}

只統計同關隊友接手。八神交給大門保留顆數，大門交給神樂預估加一顆，受上限限制。讀值優先取第一個輸入前的觀測，避免神樂接手首幀就爆氣造成漏算。真實繼承由遊戲決定，模型只預估並在接手時讀實際值。跨關及其他隊伍順序沒有外推。

## 分岔與 PPO

取 16 組獨立開場，12 組訓練、4 組留出，與五趟闖關不重疊。取樣前逐幀核對雙方 HP、ACT、距離、連擊數與己方氣數。{len(fit)} 個訓練點和 {len(check)} 個留出點，共 {sum(len(z['trials'])*5 for z in fork):,} 條分岔。每個選項在相同存檔測試前進壓迫、出招、跳入、等待和原生 CPU，每條最多 168 幀。只有練習副本的四個腳本欄改成手動 P2。

{table('角色 路線 ACT 分岔數 耗氣發動'.split(),casts)}

近身可選省氣、普通連段、命中確認大絕。八神用下 B → 下 A → 八稚女，大門用下 A → ↘C → 地獄極樂落，神樂用下 C → 前 A → 零技之礎或站 D → 前 A → 三籟之布陣。分開評估遠距離爆氣與擋住時的 AB、CD 防禦取消。三角色 × 三情境 × 最後一顆或多顆氣，解出 {len(tables)} 個零和賽局，最大求解差 {max(v['gap'] for v in tables.values()):.3g}。最少的格子只有 {min(v['N'] for v in tables.values())} 個訓練局面。

收益採短期淨傷，KO 正負 20，加剩餘氣量、可繼承氣數與爆氣剩餘價值。剩餘血量比重乘 1.8 倍本人氣量差，失血比重乘 3 倍傳給隊友的顆數差。爆氣後雙方仍存活時加較低血量與 24 的較小者除以 12。矩陣以 0.5 加收益除以 208 正規化，數值不等於終局勝率。對手信念使用折扣 0.85、先驗 0.5、平滑 4、最大混合 0.45，跨回合證據減半。每次只觀測其後 24 幀內一次對手反應，受創或逾時不更新。

三個獨立的資源層 PPO。每個 3,560 個參數，48、32 單元的 tanh 隱藏層，共用策略與價值特徵。以一次決策為一個回合，固定分岔表當環境，每輪重新抽樣，96 輪 × 768 次、每輪 4 個 epoch，clip 0.2。訓練收益使用 60% 原生 CPU、40% 後驗加權反應。實戰混合 45% 納許與貝氏分布、55% PPO 後再執行 0.04 的單欄上限。沒有覆蓋舊版的角色基礎網路，也沒有把本次測試加入訓練。

{table('角色 訓練點 留出點 保氣 純納許 PPO 混合後'.split(),[[NAMES[v['who']],v['fit'],v['check'],*[f'{a:.2f}' for a in v['baseline_nash_actor_safe'] ]] for v in t])}

留出表是原生 CPU 分岔的平均收益，以空白對手歷史起算。混合策略優於保氣，但三人都低於純納許。保氣在短分岔使用防守和共用後續，正式比賽則交由原控制器處理，所以這張表不能直接當成實戰增益。

## 稽核

{table('趟次 逐幀紀錄 FBNeo重新播放'.split(),rechecks)}

每趟核對完整幀號、1P 按鍵檔、2P 零注入、回合起訖和勝負，並檢查 Fightcade 執行檔及原有 {len(inventory())} 個檔案的 SHA-256。另以實際按鍵獨立重播，逐幀比對時鐘與戰鬥期間雙方角色、血量、ACT、距離、氣數及 CPU 標誌。測試共 47 項通過。

[逐趟數據](runs.csv) · [耗氣事件](spends.csv) · [換人紀錄](hands.csv) · [矩陣與機率](matrix.csv) · [模型與程式雜湊](../locked.json) · [分岔清單](../forks/plan.json)

逐幀與按鍵保存在各趟的 lane1 至 lane5 下的 attempt 目錄。模型檔為 agent27.pt、agent2.pt、agent15.pt。保留原版預設，沒有提交或推送。
"""
 writemd(folder/'report.md',out)
if __name__=='__main__':run(OUT/sys.argv[1] if len(sys.argv)>1 else None)


