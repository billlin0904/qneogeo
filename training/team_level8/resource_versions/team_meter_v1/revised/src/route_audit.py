from assess import *
def audit():
 out=[]
 for i in range(1,6):
  d=OUT/f'lane{i}/attempt';r=stats(d);rows=raw(d)
  for e in r['choices']:
   if e['name']=='bank':continue
   state=e['st'];w=state['who'];n=e['n']
   g=r['games'][n-1];start=g['first']+e['f']-2
   part=rows[start:min(start+61,g['end'])]
   frames=0
   for u in part:
    if u['action']!='meter/'+e['name']:break
    frames+=1
   which={'finish':'super','formation':'super'}.get(e['name'],e['name'].upper())
   spend=next((a for a in r['spends'] if a['n']==n and a['kind']==which and 0<=a['f']-e['f']<=60),None)
   upper=max(select(part[:frames+1],'combo'))
   taken=state['hp']-min(select(part[:frames+1],'hp'))
   opener=state['oh']-min(select(part[:frames+1],'opp_hp'))
   reason='耗氣發動' if spend else ('輸入期間掉血' if taken else '未見起手扣血' if not opener else '有掉血但不足兩連擊' if upper<2 else '達兩連擊但未發動')
   out.append(dict(run=i,n=n,f=e['f'],frame=start+1,who=w,opp=state['foe'],name=e['name'],stock=state['s'],gap=state['g'],opponent_act=state['y'],my_act=state['x'],controlled=frames,combo=upper,enemy_loss=opener,my_loss=taken,spent_in_60=int(bool(spend)),evidence=reason))
 return out
if __name__=='__main__':
 rows=audit()
 print(Counter((a['name'],a['evidence']) for a in rows))
 print(Counter((a['who'],a['evidence']) for a in rows if a['name']=='finish'))
 print([(a['run'],a['frame'],a['who'],a['gap'],a['controlled'],a['evidence']) for a in rows if a['name']=='abc' and not a['spent_in_60']])
