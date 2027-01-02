"""Run the diagnostic on the same six exact blocked hits and seven MAX decisions."""
from assess import *
from report_meter import table,writemd
def check_ab():
 results=[]
 for trial in (1,3,4):
  d=OUT/f'lane{trial}/attempt'
  a=raw(d);rs=read(d/'results.json')
  path=OUT/f'abtest{trial}'
  assert (path/'verify.log').read_text().splitlines()[-1].startswith('complete')
  branches=list(csv.DictReader((path/'audit.csv').open()))
  for e in meter_events(d):
   if e.get('name')!='ab':continue
   p=rs[e['n']-1]['first']+e['f']-2
   keys={int(b['pad']):int(b['seen']) for b in branches if int(b['at'])==p and int(b['delay'])==0}
   pad=int(a[p]['p1'])
   assert keys[pad]==-1 and keys[257]==57 and keys[514]==118
   results.append([trial,e['n'],e['f'],p+1,pad,keys[pad],keys[257],keys[514]])
 assert len(results)==6
 return results
def check_max():
 d=OUT/'lane1/attempt';rows=raw(d)
 assert (OUT/'maxcheck/verify.log').read_text().splitlines()[-1].startswith('complete')
 entries=[]
 for line in (OUT/'maxcheck/power.csv').read_text().splitlines():
  f,w,s,flag,timer,old=map(int,line.split(','))
  success=any(int(r['meter'])<s and int(r['my_act'])==77 for r in rows[f:f+18])
  entries.append([f+1,NAMES[w],s,old,int(bool(flag&16)),timer,int(success)])
 return entries
if __name__=='__main__':
 ab=check_ab();mx=check_max();print(ab);print(mx)
 msg="""# 輸入層查核

## 方向與防禦取消

首輪六次 AB 都是神樂。從每次輸入前的正確狀態做離線分岔。每個點比較前、後、中立 AB 及 CD，延遲 0 到 12 幀，按住 4 幀，每條觀察 44 幀。下表只列原本的出手時機，不挑最好的延遲。原本的方向 AB 在六次嘗試都沒有耗氣，去掉方向後六次都耗氣進入 ACT 57。這只證實能發動，沒有驗證發動後必能反擊。

按鍵值 385 或 321 為含水平方向的 AB。−1 表示沒有耗氣。欄內其他數字為扣氣時的動作代碼。

"""+table('趟次 回合 回合幀 全程幀 原按鍵 原方向AB 中立AB CD'.split(),ab)+"""

## 爆氣有效時間

冷開機重播首輪第一趟，核對每次選 ABC 時、送按鍵前的狀態。舊欄位是角色區域的 +0x1bb。新版以 +0xe1 的 0x10 位元判斷，另查 +0xea 的倒計時。位址以 Python 使用的本機位元組序表示。畫面已在 MAX 時不可再次爆氣。

"""+table('全程幀 角色 顆數 舊欄位 MAX 倒計時 18幀內耗氣進入ACT77'.split(),mx)
 writemd(OUT/'corrections.md',msg)
