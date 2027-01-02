"""Three complete sets of logs, one comparable report. No resampling or retries."""
from report_meter import *
from confirm_meter import overview
from route_audit import audit
from verify_input import check_ab,check_max
from importlib import import_module
import route_audit
import subprocess as sp

def endtext(d):
 f=read(d/'finish.json')
 return '通關' if f['clear'] else str(f['stages'])
def info(dirs,version):
 matches=[stats(d) for d in dirs]
 if version!='原版':
  for d in dirs:
   assert read(d/'verified.json')['frames']==read(d/'finish.json')['played']
 z=tally(matches)
 counts=freq(z['spends'])
 confirm,groups=overview(dirs)
 won=sum(read(d/'finish.json')['clear'] for d in dirs)
 games=z['games']
 gaps=[a for a in z['hands'] if a['end']==0]
 nb=sum(a['stock']==0 for a in confirm)
 summary=[version,str(won)+'/5',wl(z),f"{sum(g['outcome']=='W' for g in games)/len(games):.1%}",counts['super'],counts['ABC'],counts['AB'],counts['CD']]
 endstat=[version,f'{nb}/{len(confirm)}',f'{nb/len(confirm):.1%}',f"{len(gaps)}/{len(z['hands'])}",sum(a['received'] for a in z['hands'] if a['who']==27),sum(a['received'] for a in z['hands'] if a['who']==2)]
 dec=[]
 if version!='原版':
  route_audit.OUT=dirs[0].parents[1]
  r=audit()
  emit(route_audit.OUT/'analysis/decision_audit.csv',r)
  dec=[version,len(z['choices']),sum(g['updates'] for g in matches)]
  for key in ['finish','abc','ab','cd']:
   a=[b for b in r if b['name']==key or key=='finish' and b['name']=='formation']
   dec.append(f"{sum(b['spent_in_60'] for b in a)}/{len(a)}")
  dec.append(sum(a['match'] for a in z['hands']))
  print(version,Counter(b['evidence'] for b in r if b['name'] in ('finish','formation')))
 print(summary,groups,endstat,dec)
 return summary,endstat,dec,groups,[dict(version=version,**row) for row in confirm]
def main():
 ab=check_ab();mx=check_max()
 assert len(ab)==6 and sum(e[4] for e in mx)==7
 assert all(a[4]+a[6]==1 for a in mx)
 assert read(OUT/'locked.json')==seal()
 assert read(OUT/'frozen.json')==inventory()
 r=OUT/'revised'
 paths=[OLD,sorted(OUT.glob('lane?/attempt')),sorted(r.glob('lane?/attempt'))]
 versions=['原版','氣量首輪','氣量修正版']
 assert all(len(a)==5 for a in paths)
 for p in paths:
  assert [read(d/'finish.json')['delay'] for d in p]==DELAYS
 a=[info(p,v) for p,v in zip(paths,versions)]
 emit(OUT/'confirm_windows.csv',[x for g in a for x in g[4]])
 rows=[[i+1,delay,*[endtext(p[i]) for p in paths]] for i,delay in enumerate(DELAYS)]
 print(rows)
 total=sum(read(d/'finish.json')['played'] for p in paths[1:] for d in p)
 clears=[(v,i+1,read(d/'results.json')[-1]) for v,p in zip(versions[1:],paths[1:]) for i,d in enumerate(p) if read(d/'finish.json')['clear']]
 print([(v,i,e['who'],e['hp']) for v,i,e in clears])
 rr=read(r/'training.json')
 text=f"""# 八神、大門、神樂｜氣量管理與 Level 8 闖關

**首輪第 4 趟打通，第 8 關由大門剩 7 HP 擊倒路卡爾。** 八神先敗。大門第 29 回合的第 3,070 幀剩 7 HP，對手還有 33 HP。之後大門沒有再扣血，第 3,365 幀保留一顆氣，第 3,431 幀結束對戰。上一關最後是雙方同時歸零，大門與八神的那一局按平手計，遊戲讓我方晉級。

## 同五個開局的實戰

{table('版本 通關 回合 勝率 大絕 爆氣 AB防消 CD防消'.split(),[x[0] for x in a])}

{table('趟次 開局等待幀 原版 首輪 修正版'.split(),rows)}

數字表示止步關卡。勝率分母含平局。使用 Fightcade 的 FBNeo 本機 AES 8-EXPERT、TEAM PLAY，原版沿用既有五份完整紀錄。每輪固定同五個開場，不讀檔、不續關。兩輪新跑共 {total:,} 幀，全數另從開機重播，逐幀檢查計時器，戰鬥幀另核對雙方角色、HP、ACT、距離、我方氣數及電腦控制狀態。

這些開場曾用來測試，樣本也少。第二輪還使用首輪漏發情形來修正控制，屬於回歸測試。兩輪各自保留，不能將每趟較好的結果挑出來算通關率。

## 氣是否留到需要的時候

{table('版本 連段時無氣 比例 交棒時零顆 大門接收總顆數 神樂接收總顆數'.split(),[x[1] for x in a])}

{table('版本 角色 命中窗口 當下零顆 40幀內接大絕'.split(),[[v,*row] for v,g in zip(versions,a) for row in g[3]])}

從實戰紀錄挑出常用連段的第二擊或後續，要求連擊數增加、對手同步掉血且還有血。八神取下 A 或前 A，大門取頭上揮擊，神樂取下 A 或前 A，且前 52 幀有對應起手。這是觀察留氣的窗口，沒有逐次證明可以取消。動作代碼及條件見 confirm_meter.py。[逐筆紀錄](confirm_windows.csv)

## 選招有沒有真的發動

{table('版本 資源決策 貝氏更新 大絕 爆氣 AB防消 CD防消 換人預估吻合次數'.split(),[x[2] for x in a[1:]])}

分數為同類動作在 60 幀內進入耗氣 ACT 的次數除以選擇次數。實戰總表也包括原控制器自己發動的招式。首輪 20 次選大絕中，12 次沒有看到起手扣血、5 次輸入期間自己掉血、2 次對手掉血卻不到兩連擊，僅 1 次進入大絕。命中確認未通過會停手，不能把選到的次數當成實際發動。

[首輪逐次決策](analysis/decision_audit.csv) · [修正版逐次決策](revised/analysis/decision_audit.csv)

## 為什麼另做修正版

- 在六個防守漏發點各測 52 組按法和時機。原時機帶方向 AB 為 0/6，方向放開後按 AB 為 6/6。
- 第一趟中七次無效爆氣，輸入前 MAX 都還有效。改查實際 MAX 位元，也排除兩個重複爆氣的樣本。
- 兩輪各算 18 個零和矩陣。修正版在原 598 點中沿用符合條件的 596 點，未改動的分岔重用，重跑 995 條 AB 分岔後合計 8,125 條。重訓三個獨立資源 PPO，沒有覆寫原有角色網路。
- 這次模型只看最多 168 幀的攻防，隊友繼承靠估值。留出測試的三位角色都未超過純納許。高頻花氣跟後面的無氣窗口增加同時出現，還不能由此判定哪次花氣造成輸局。

**建議保留原版預設。** 下一輪可在同一個防守或爆氣決策點分岔，分別花氣和留氣，續打到換人或該關結束，以隊伍過關結果估計最後一顆氣的價值。

[首輪數據與訓練細節](analysis/report.md) · [AB 與 MAX 修正證據](corrections.md) · [修正版數據與訓練細節](revised/analysis/report.md) · [首輪通關按鍵核對](lane4/attempt/verified.json) · [最終戰逐幀紀錄](lane4/attempt/frames.csv)
"""
 writemd(OUT/'comparison.md',text)
if __name__=='__main__':main()
