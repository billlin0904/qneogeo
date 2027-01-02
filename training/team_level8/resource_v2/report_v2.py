"""Export paired results and mechanistic checks. Read-only on trial records."""
from evaluate_v2 import *
import numpy as np
from long_games import rows
ARMS=['base','revised','long','guarded']
LABELS=['原隊伍','短期 v1 修正版','長續打 v2','長續打 v2 加驗證門檻']
MOVE={'save':'省氣','cash':'大絕','formation':'三籟','cd':'防消 CD','ab':'防消 AB','abc':'爆氣'}
CTX={'confirm':'首擊命中','space':'遠距','defend':'防守接觸'}
def csvfile(name,items):
 if not items:return
 with (DEST/name).open('x',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(items[0]))
  writer.writeheader();writer.writerows(items)
def pct(n,d):
 return f'{100*n/d:.1f}%' if d else '—'
def frac(n,d):
 return f'{n}/{d}（{pct(n,d)}）'
def md(header,body):
 return ['| '+' | '.join(header)+' |','|'+'---|'*len(header)]+['| '+' | '.join(map(str,r))+' |' for r in body]+['']
def metrics(s):
 return [frac(s['clear'],s['loops']),frac(s['wins'],s['rounds']),frac(s['dry'],s['windows']),frac(s['converted'],s['windows']),s['uses']]
def compare(u,v):
 # Unit of resampling is the complete paired cold start, never the frame.
 rng=np.random.default_rng(74901)
 idx=rng.integers(0,len(u),(20000,len(u)))
 def vector(data,k):return np.array([z[k] for z in data],dtype='f8')
 x,y=vector(u,'clear'),vector(v,'clear')
 a,b=int(sum(x>y)),int(sum(y>x));n=a+b
 p=min(1.,2*sum(math.comb(n,j) for j in range(min(a,b)+1))/2**n)
 def ci(num,den):
  def boot(z):return vector(z,num)[idx].sum(1)/vector(z,den)[idx].sum(1)
  def mean(z):return vector(z,num).sum()/vector(z,den).sum()
  point=(mean(u)-mean(v))*100;lo,hi=np.quantile((boot(u)-boot(v))*100,[.025,.975])
  return f'{point:+.1f} [{lo:+.1f}, {hi:+.1f}]'
 return [f'{a}／{b}',ci('clear','loops'),f'{p:.4f}',ci('dry','windows'),ci('converted','windows')]

def summarize():
 allstats={};detail=[];transitions=[];pays=[];opportunities=[]
 for arm in ARMS:
  allstats[arm]=[]
  for d in TEST:
   p=folder(arm,d)
   s=audit(arm,d)
   if arm in ARMS[2:]:
    rep=read(p/'replicated.json')
    assert rep['pad']==sha(p/'p1.u16') and rep['live']==sum(g['frames'] for g in s['games'])
    assert rep['frames']*2==(p/'p1.u16').stat().st_size
   allstats[arm].append(s)
   detail.append(dict(arm=arm,delay=d,stage=s['finish']['stages'],final=s['games'][-1]['enemy'],**summary([s])))
   for tgt,items in [(transitions,s['hands']),(pays,s['spends']),(opportunities,s['openings'])]:
    tgt.extend(dict(arm=arm,delay=d,**a) for a in items)
  print(arm,summary(allstats[arm]),flush=True)
 for file,items in [('runs.csv',detail),('handoffs.csv',transitions),('spending.csv',pays),('windows.csv',opportunities)]:csvfile(file,items)
 return allstats

def table_branch():
 forks=rows()
 detail=[]
 for r in forks:
  s=r['st']
  for a in r['arms']:
   detail.append(dict(**s,**{k:a.get(k) for k in ['action','h','q','frames','stock','end','wait','next_who','next_foe','next_hp','next_oh','next_s','reward','obs','peak','spent','opening','pad','sha']}))
 csvfile('branches.csv',detail)
 T=read(ROOT/'games.json')['tables']
 games=[]
 for k,t in T.items():
  for i,a in enumerate(t['actions']):
   games.append(dict(cell=k,n=t['n'],action=a,p=t['p'][i],mean=t['mean'][i],value=t['value'],duality_gap=t['gap'],
       **dict(zip(t['columns'],t['M'][i])),support=t['support'],opponent_equilibrium=t['q']))
 csvfile('matrix.csv',games)
 return forks,T
def report(data):
 forks,T=table_branch()
 S={arm:summary(data[arm]) for arm in ARMS}
 per=[dict(arm=arm,role=NAMES[w],**summary(data[arm],w)) for arm in ARMS for w in ORDER]
 csvfile('roles.csv',per)
 match=[(arm,i,summary([z])) for arm in ARMS for i,z in enumerate(data[arm])]
 diffs=[]
 for arm in ARMS[2:]:
  for ctrl in ARMS[:2]:
   xy=[[s for a,i,s in match if a==k] for k in [arm,ctrl]]
   diffs.append([LABELS[ARMS.index(arm)]+' − '+LABELS[ARMS.index(ctrl)],*compare(*xy)])
 doc=['# 八神、大門、神樂｜Level 8 氣量續打實驗','',
 '在本機 FBNeo 的 KOF ’98 家用 TEAM PLAY，固定八神 → 大門 → 神樂。每趟一枚信用，不續關、不讀檔重打。對手為原生 Level 8 CPU。沒有使用 Fightcade 配對或操控真人。','',
 '## 通關與大絕','']
 doc+=md(['策略','通關','勝回合','二擊時沒氣','二擊後 40 幀內發動大絕','大絕總發動'],[[label,*metrics(S[arm])] for label,arm in zip(LABELS,ARMS)])
 doc+=['「二擊」沿用 v1 口徑。指定起手後 52 幀內，對手仍有血、再扣血，連擊增至至少 2 且動作符合指定銜接。這是潛在取消機會，不能保證每一筆都能接。發動按氣珠確實下降且當幀是對應大絕 ACT 計，沒有把選招或輸入當作命中。回合數受闖關長短影響。','']
 for arm in ARMS[2:]:
  z=S[arm]
  doc+=[f'**{LABELS[ARMS.index(arm)]}** 相對短期版，二擊缺氣比例從 {pct(S["revised"]["dry"],S["revised"]["windows"])} 變為 {pct(z["dry"],z["windows"])}，大絕轉換比例從 {pct(S["revised"]["converted"],S["revised"]["windows"])} 變為 {pct(z["converted"],z["windows"])}。通關 {z["clear"]}/11，原隊伍為 {S["base"]["clear"]}/11。','']
 doc+=['## 同開局配對比較','',
 '差異以百分點表示，方括號為按整趟開局配對重抽 20,000 次的 95% 區間。通關另列雙尾精確 McNemar 檢定。11 個固定開局僅供診斷，沒有宣稱優越性。','']
 doc+=md(['對照','前者獨過／後者獨過','通關差','p','缺氣差','大絕轉換差'],diffs)
 def ending(z):
  g=z['games'][-1]
  return '通關' if z['finish']['clear'] else f"第 {g['stage']} 關 {g['enemy']}"
 doc+=md(['開局等待幀',*LABELS],[[d,*[ending(data[a][i]) for a in ARMS]]for i,d in enumerate(TEST)])
 doc+=['## 最後一顆氣花在哪裡','']
 doc+=md(['版本','角色','爆氣','防消 AB','防消 CD','大絕','其他','二擊時沒氣','二擊轉大絕'],[[LABELS[ARMS.index(z['arm'])],z['role'],*[z['last_costs'].get(k,0) for k in ('ABC','AB','CD','super','other')],frac(z['dry'],z['windows']),frac(z['converted'],z['windows'])] for z in per])
 doc+=['上表的五種用途只計消耗前恰有一顆氣。最右兩欄的分母涵蓋所有二擊機會，包含零顆與多顆。','']
 doc+=md(['版本','資源決策','貝氏更新','λ > 0','風險截斷','選擇大絕收尾','二擊後對應發動'],[[LABELS[ARMS.index(arm)],s['n'],s['bayes'],s['positive'],s['cap'],s['choices'].get('cash',0)+s['choices'].get('formation',0),s['confirm_cast']] for arm,s in S.items() if arm in ARMS[2:]])
 doc+=['「對應發動」以資源模組選擇後 44 幀內、發動前至少兩擊且實際耗氣篩選。原控制器也能自行發動，故這個數字與總發動數不同。','']
 return doc,forks,T

def detail(doc,forks,T,data):
 doc+=['## 同狀態分岔例子','',
 '這裡展示的是分岔當下的可選結果，沒有把它當成模型在正式通關時真的做出相同選擇。時間從分岔後開始算。','']
 items=[]
 for d,n,f in [(9,6,2070),(134,11,140),(115,3,939),(60,10,1)]:
  row=next(r for r in forks if (r['st']['src'],r['st']['n'],r['st']['rf'])==(d,n,f))
  s=row['st'];foe=read(source(d)/'results.json')[n-1]['enemy']
  for a in row['arms']:
   use='、'.join('+'+str(t)+' 幀 '+au.SPECS[s['who']].get(x,au.use(s['who'],x)) for t,x,k in a['spent'])
   items.append([f'd{d:03d} R{n} F{f}',NAMES[s['who']]+' 對 '+foe, MOVE[a['action']],use or '無',f"{a['h']}–{a['q']}",{'handoff':'我方換人','next_cpu':'敵方換人','clear':'過關','out':'敗退'}[a['end']]])
 doc+=md(['局面','對戰','第一決策','往後實際耗氣','結束血量','終點'],items)
 doc+=['例如八神對金卡法，防住後省氣能在後面接到八稚女，18 比 17 取勝。當下 AB 也能贏，且血差更大，CD 路線則輸掉。對百合時，直接確認接八稚女勝過省氣。這些反例說明，知道手上剩幾顆，還不夠判斷該不該花。','',
 '## 怎麼訓練','',
 '採用原本的本機 Level 8 角色控制器和相同角色順序。從 12 趟開局取 195 個訓練局面，另 4 趟取 51 個驗證局面。11 趟正式對照的等待幀事先寫在 protocol.json，與前兩組不重疊。正式對照採 11 個已完成的本機原隊伍開局，未完成的 d081 未納入。開局和第一名對手角色相同，後續 CPU 順序與亂數可能受打法和過關時間影響。','',
 '每個局面複製同一份遊戲狀態，核對雙方 RAM 雜湊，第一個決策不同，之後由原隊伍續打。控制器記憶在每個分岔開頭對稱重設，沒有聲稱還原當時的完整控制器記憶。原生 CPU 自行操作。分岔只用於離線訓練與診斷，實戰沒有偷看後續反應。','',
 '595 條路線中，256 條敵方換人、177 條我方換人、97 條過關、65 條隊伍敗退。換人時等到下一名角色可操作，讀取血量與氣量。全部用存檔和實際按鍵重播，核對勝負血量、氣量、耗氣、結束幀與交接。兩條在結算後第 3 或 16 幀才增減氣珠，已使用下一名角色上場的實際讀值。','',
 '過關收益為 1，敗退為 0。換人收益採 65% 本回合勝負（平手 0.5）、14% 交接血量優勢、12% 實際氣量價值（1 − 2^(-氣數)）、9% 後續第一次符合條件的兩擊機會是否有氣（未出現計 0.5，限分岔後起手）。這些權重是本次實驗設定，收益不是預測勝率，也沒有續打到整趟通關。','',
 '按角色、情境及剩一顆或多顆分成 18 組，另解神樂兩張縮小合法招式表的子矩陣。防守可省氣、AB 或 CD，遠距可省氣或爆氣。命中後可省氣收尾或接八稚女、地獄極樂落、零技之礎，神樂符合條件時另可選三籟之布陣。付費收尾前會再確認第二擊、對手扣血、動作與氣量。','',
 '四欄是前衝、打擊、空中、等待。用同一局面的省氣分岔在前 32 幀觀測到的 CPU 反應為全列分組，沒有強制 CPU 逐欄出招。以同角色、同情境另一氣量組的 3 筆等效樣本平滑平均值，再用 3 筆平滑各欄，無觀測欄位回退到平均。這是按反應分組的收益矩陣，不能當成每種對手反制都已實測。對雙方各解一次線性規劃，求得零和納許均衡，最大對偶差 '+f"{max(t['gap'] for t in T.values()):.2g}。",'',
 '貝氏計數依角色、情境區分，折扣 0.85，先驗各 0.5，跨回合減半，適應量為 0.45 n/(4+n)。決策採 45% 納許加貝氏的分布與 55% PPO 分布，逐欄相對納許的預測損失上限 0.04。遠距持續站立只抽一次，避免反覆抽到終究爆氣。','',
 '三個獨立的資源 PPO 採 32、16 單元雙隱層，八神與大門各 1,831 個參數，神樂 1,863 個。以分岔表作單次決策環境，抽樣當前策略，報酬由 80% 同局面真實續打與 20% 後驗加權矩陣的相對省氣差構成。每局面模擬 12 種歷史長度，訓練 96 輪，每輪抽 768 次、4 輪小批次更新，裁切 0.2，種子 38429 加角色編號。這些抽樣重複利用 195 筆局面，沒有增加獨立樣本。既有三人的基底權重保持原樣。','',
 '## 納許混合與資料覆蓋','']
 table=[]
 for k,t in T.items():
  if k.endswith('/short'):continue
  w,c,s=k.split('/')
  table.append([NAMES[int(w)],CTX[c],'1' if s=='last' else '≥2',t['n'],' / '.join(map(str,t['support'])),'、'.join(MOVE[a]+f' {p:.1%}' for a,p in zip(t['actions'],t['p']) if p>1e-6)])
 doc+=md(['角色','情境','氣數','訓練局面','衝 / 打 / 空 / 等','納許分布'],table)
 doc+=['神樂只剩一顆且首擊命中的訓練局面僅 1 筆。命中後常因對手硬直而沒有可觀測反應，這些格子特別依賴平滑，不能據此認定某套收尾必勝。','',
 '## 追加的採用門檻','',
 '看到完整版前八趟失利後追加這項實驗。對 51 個驗證局面另跑原隊伍，不干預第一手，並核對相同起點和重播。按角色與情境，僅在新版無歷史後驗下的期望收益高於原隊伍時，才交由新版決定。此門檻只依 4 趟驗證開局估值。正式對照重用了首輪開局，所以這一版屬探索性，不能當成新的盲測。','']
 gates=read(ROOT/'incumbent/gate.json')
 doc+=md(['角色','情境','驗證樣本','平均收益差','採用'],[[NAMES[int(k.split('/')[0])],CTX[k.split('/')[1]],z['n'],f"{z['delta']:+.4f}",'新版' if z['enabled'] else '原控制器'] for k,z in gates.items()])
 doc+=['## 驗證與存檔','',
 '原隊伍、v1 修正版與兩種長續打策略使用相同的本機 AES 控制器版本、基礎矩陣、角色順序及開局。完整版和加門檻版各 11 趟均以實際按鍵從冷開機重播，逐戰鬥幀核對雙方 HP、ACT、距離、連擊、氣量、角色與計時器。正式測試沒有讀檔、續關或重試。試跑曾在同一程序切換模擬器時中斷，正式分岔改成每個程序只建一個核心，試跑不併入訓練。','',
 '42 項隊伍測試、5 項資源測試以及 6 項含門檻的測試通過。後一組含相同測試在門檻版的重跑。封存清單 preserved.json 所列 '+str(len(frozen()))+' 個既有項目雜湊未變。未部署、未改預設、未簽入或推送。','',
 '矩陣與分岔資料見 [matrix.csv](matrix.csv) 和 [branches.csv](branches.csv)。另存 [逐趟對照](runs.csv)、[分角色結果](roles.csv)、[交接氣量](handoffs.csv)、[耗氣](spending.csv)、[二擊窗口](windows.csv)。逐幀紀錄、按鍵與貝氏紀錄在上一層 local 目錄。','']
 return doc
if __name__=='__main__':
 DEST=ROOT/(sys.argv[1] if len(sys.argv)>1 else 'analysis')
 DEST.mkdir()
 assert frozen()==read(ROOT/'preserved.json')
 data=summarize()
 doc,forks,T=report(data)
 detail(doc,forks,T,data)
 save(DEST/'summary.json',{arm:summary(z) for arm,z in data.items()})
 with (DEST/'report.md').open('x',encoding='utf8') as f:f.write('\n'.join(doc))

