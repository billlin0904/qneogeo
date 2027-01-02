"""Post-hoc diagnostic limited to openings with *exactly* one stock in the HUD."""
from shared import *
from report_v2 import ARMS,LABELS,md,frac
def insert(doc,folder):
 with (folder/'windows.csv').open(encoding='utf-8-sig') as f:
  ev=[z for z in csv.DictReader(f) if int(z['stock'])==1]
 body=[]
 for a,label in zip(ARMS,LABELS):
  row=[]
  for w in (*ORDER,None):
   xs=[e for e in ev if e['arm']==a and (w is None or int(e['who'])==w)]
   row.append(frac(sum(int(z['super40']) for z in xs),len(xs)))
  body.append([label,*row])
 extra=['## 已經留到一顆，打中後有沒有拿來接大絕','',
  '只篩第二擊當下恰好剩一顆氣的窗口。左邊是 40 幀內實際發動大絕的次數，右邊是符合條件的次數。各策略抵達的局面不同，這張表不能當成同狀態的因果比較。','']
 extra+=md(['策略','八神','大門','神樂','合計'],body)
 extra+=['**八神會省，卻仍常錯過花氣時機。** 完整版在剩一顆的 50 個窗口裡只發動兩次八稚女，其他角色也不應共用這個偏好。大門在相同氣數條件下有 9/11 的轉換，但完整版在防消 AB 花掉最後一顆達 53 次。神樂在加門檻版有 14/15 的整體轉換，剩一顆的機會卻只有兩筆。','',
 '完整版通關的是 d106，大門剩 12 HP 擊敗路卡爾。加門檻版通過 d057 和 d074，都是大門擊敗路卡爾，分別剩 49 和 17 HP。這三趟都是原隊伍沒有過的開局，但也都沒保住原隊伍原先通過的四趟。','',
 '**決定先保留原隊伍。** 長續打改善短期版的缺氣問題，加門檻後仍未追上原隊伍的大絕轉換率。下一個最有用的實驗是從八神「第二擊已確認且剩一顆」的可取消幀分岔，直接比較八稚女和省氣收尾，隔離起手距離和第二擊落空的干擾。','']
 return doc.replace('## 同狀態分岔例子','\n'.join(extra)+'\n## 同狀態分岔例子')
if __name__=='__main__':
 p=ROOT/'analysis'/'report.md'
 doc=p.read_text(encoding='utf8')
 if '## 已經留到一顆' not in doc:p.write_text(insert(doc,p.parent),encoding='utf8')

