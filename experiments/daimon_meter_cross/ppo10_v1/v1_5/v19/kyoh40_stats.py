from pathlib import Path
import csv, json, collections, itertools,statistics
from collections import Counter
root=Path(__file__).resolve().parent
path=root/'human/20261227-020615'
R=json.loads((path/'results.json').read_text())
D={}
def gap(r):return abs(r['kyo_x']-r['daimon_x'])
for i,n,*rest in R:
 with (path/f'round-{i:02d}.csv').open(encoding='utf8') as f:
  D[i]=[dict((k, int(v) if k in 'frame kyo_pad daimon_pad kyo_hp daimon_hp kyo_act daimon_act kyo_x daimon_x daimon_stock timer_bcd'.split() else v) for k,v in r.items() if k in 'frame kyo_pad daimon_pad kyo_hp daimon_hp kyo_act daimon_act kyo_x daimon_x daimon_stock timer_bcd action events'.split()) for r in csv.DictReader(f)]
 assert len(D[i])==n

def seq(i,a):
 L=D[i]
 for j,r in enumerate(L):
  if r['kyo_act']==a and (j==0 or L[j-1]['kyo_act']!=a):
   h=j+1
   while h<len(L) and L[h]['kyo_act']==a:h+=1
   yield j,h,L[j:h]

audit=root/'audit_20261227_020615'
with (audit/'ram.csv').open() as f:
 for raw in csv.DictReader(f):
  r=D[int(raw.pop('round'))][int(raw.pop('frame'))-1]
  r.update({k:int(v) for k,v in raw.items()})
def guard(r,t):
 return r['d_guard']<t['d_guard'] and 26<=r['daimon_act']<=38
def loss(r,t):return t['daimon_hp']-r['daimon_hp']
def hit(r,t):return t['kyo_hp']-r['kyo_hp']
def times(i,j,h):return ((k,D[i][k],D[i][k-1]) for k in range(j,h))

def contact(r,t):
 return 0<r['d_stop']<128 and (t['d_stop']>=128 or r['d_stop']>t['d_stop'])
def isblock(r,t):
 return contact(r,t) and r['d_flags']&96==32 and 26<=r['daimon_act']<=38

def load(name):
 out={}
 with (audit/(name+'.csv')).open() as f:
  for d in csv.DictReader(f):
   key=(int(d['round']),int(d['frame']),d['arm'])
   assert key not in out
   out[key]={k:(int(v or 0) if k not in ['acts','arm'] else v) for k,v in d.items()}
 return out
b=load('expanded')
f=load('follow')
assert len(f)==154 and len(b)==1440
def write(name,rows):
 with (audit/name).open('w',newline='',encoding='utf-8-sig') as out:
  w=csv.DictWriter(out,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
rounds=[];records=[]
for i,n,kh,dh,winner in R:
 L=D[i]
 assert len(L)==n and L[-1]['kyo_hp']==kh and L[-1]['daimon_hp']==dh
 assert all(r['frame']==j+1 and 'd_guard' in r for j,r in enumerate(L))
 assert all(loss(r,t)>=0 and hit(r,t)>=0 for k,r,t in times(i,1,n))
 attacks=[(j,r['kyo_act']) for j,r in enumerate(L) if 80<=r['kyo_act']<250 and (not j or L[j-1]['kyo_act']!=r['kyo_act'])]
 rr=[]
 for j,h,q in seq(i,236):
  event=j+1;st=q[0]
  m=attacks.index((j,236))
  series=0
  if m>=2 and attacks[m-2][1]==97 and attacks[m-1][1]==90:
   v,w=attacks[m-2][0],attacks[m-1][0]
   end1=next(t for t in range(v,w+1) if L[t]['kyo_act']!=97)
   end2=next(t for t in range(w,j+1) if L[t]['kyo_act']!=90)
   series=int(w-end1<=55 and j-end2<=55)
  damage=[k for k,r,t in times(i,j,h) if loss(r,t)]
  block=[k for k,r,t in times(i,j,h) if isblock(r,t)]
  real=L[j-1]['daimon_hp']-q[-1]['daimon_hp']
  assert b[i,event,'real']['loss6']==real and not (damage and block)
  z=dict(round=i,frame=event,end=h,kyo_x=st['kyo_x'],daimon_x=st['daimon_x'],gap=gap(st),
   d_wall=int(min(st['daimon_x'],768-st['daimon_x'])<=64),start_act=st['daimon_act'],prior_2B_5B=series,
   real_loss=real,real_hit_frames=' '.join(str(k+1) for k in damage),real_guard_frames=' '.join(str(k+1) for k in block),
   first_hit_policy=L[damage[0]]['action'] if damage else '',first_hit_act=L[damage[0]]['daimon_act'] if damage else '',
   real_ab=int(any(r['action']=='startup_ab' for r in q)),jump_selected_after=int(any('policy:ppo_jump_d' in r['events'] for r in q[1:])),
   before_hit_jump_pick=int(bool(damage) and any('policy:ppo_jump_d' in r['events'] for r in L[j+1:damage[0]+1])))
  for key in ['stand','AB8','214B','214D']:
   x=b[i,event,key]
   z[key+'_loss6']=x['loss6']
   if key!='stand':
    z[key+'_motion']=x['roll'] if key=='AB8' else int(('135' if key=='214D' else '134') in x['acts'].split())
    z[key+'_hp90']=x['loss'];z[key+'_cross90']=int(bool(x['cross']));z[key+'_f90']=x['frames']
  z['ab_start_frame']=event+b[i,event,'AB8']['input_at'] if b[i,event,'AB8']['input_at'] else ''
  z['ab_cross_frame']=event+b[i,event,'AB8']['cross'] if b[i,event,'AB8']['cross'] else ''
  for k in ('throw_at','grab_at','miss_at','loss_at','throw_damage'):
   entry=f.get((i,event,'AB8'),{}).get(k)
   z['ab_'+k]=event+entry if entry and k.endswith('_at') else entry or ''
  rr.append(z)
 records+=rr
 row=dict(round=i,frames=n,winner='Kyo' if not winner else 'Daimon',kyo_hp=kh,daimon_hp=dh,
  n6B=len(rr),hurt6B=sum(r['real_loss']>0 for r in rr),guard6B=sum(bool(r['real_guard_frames']) for r in rr),ab6B=sum(r['real_ab'] for r in rr),
  links2B5B6B=sum(r['prior_2B_5B'] for r in rr))
 for key,a in [('6B',236),('5B',90),('2B',97),('3D',235),('jD',123),('act156',156)]:
  row['lost_'+key]=sum(loss(r,t) for k,r,t in times(i,1,n) if r['kyo_act']==a)
 row['hit2B_vs_reply2A']=sum(int(loss(r,t)>0 and r['kyo_act']==97 and r['daimon_act']==80 and r['action'] in ('block_2a','block_2a_stop')) for k,r,t in times(i,1,n))
 row['tenchi_whiffs']=sum(r['daimon_act']==194 and t['daimon_act']!=194 for k,r,t in times(i,1,n))
 row['tenchi_caught']=sum(r['daimon_act']==155 and t['daimon_act']!=155 for k,r,t in times(i,1,n))
 row['lost_during_jump_policy']=sum(loss(r,t) for k,r,t in times(i,1,n) if r['action']=='ppo_jump_d')
 rounds.append(row)
write('rounds.csv',rounds);write('kyo6b.csv',records)
late=[r for r in records if r['round']>=23]
assert len(late)==77 and sum(r['real_loss'] for r in late)==300
for arm in ('stand','AB8','214B','214D'):
 print(arm,sum(r[arm+'_loss6'] for r in late),sum(r[arm+'_loss6']>0 for r in late),sum(r.get(arm+'_motion',0) for r in late))
print('wins',Counter(r['winner'] for r in rounds),'frames',sum(r['frames'] for r in rounds))
print('chains',sum(r['prior_2B_5B'] for r in late),'later jumps',sum(r['jump_selected_after'] for r in late),sum(r['before_hit_jump_pick'] and r['first_hit_policy']=='ppo_jump_d' for r in late))
print('corner & ab',sum(r['d_wall'] and r['AB8_motion'] for r in late),sum(r['d_wall'] and r['AB8_motion'] and r['AB8_cross90'] for r in late))
print('at risk',sum(r['real_loss']>0 and r['AB8_motion'] and r['d_wall'] for r in late))
