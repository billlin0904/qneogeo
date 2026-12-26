from pathlib import Path
from collections import defaultdict,Counter
import csv,gzip,json
B=Path(__file__).resolve().parent
R=B/'results'
src=B.parent/'v19/audit_20261227_020615'
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def key(y):return int(y['round']),y['kind'],int(y['point'])
def nsum(a,k):return sum(int(z[k]) for z in a)
def count(a,k):return sum(int(z[k])>0 for z in a)
def summary():
    d=B/'human'
    tr=read(d/'replay.csv')
    assert len(tr)==40 and all(nsum(tr,k)==75438 for k in ('frames','state_exact','pad_exact','action_exact'))
    branch=read(d/'paired.csv')
    cont=read(d/'continuous.csv')
    assert len(cont)==40
    log=defaultdict(list)
    with gzip.open(d/'branches.csv.gz','rt') as f:
        for r in csv.DictReader(f):log[key(r)].append(r)
    assert len(branch)==len(log)==242
    base={(int(v['round']),int(v['frame'])):v for v in read(src/'kyo6b.csv')}
    oldram={}
    orows={}
    for i in range(1,41):
        orows[i]=read(B.parent/f'v19/human/20261227-020615/round-{i:02d}.csv')
    for z in branch:
        i,t,j=key(z)
        h=log[key(z)]
        assert len(h)==int(z['new_n'])
        assert all(int(r['frame'])==int(z['start'])+k and r['kyo_pad']==orows[i][int(r['frame'])-1]['kyo_pad'] for k,r in enumerate(h))
        def find(pred,limit=999):
            return next((int(r['frame']) for r in h[:limit] if pred(r)),0)
        wall=int(base[i,j]['d_wall']) if t=='6B' else -1
        if t=='6B':assert int(z['old_loss6'])==int(base[i,j]['real_loss'])
        first6end=next((k for k,r in enumerate(h) if r['kyo_act']!='236'),len(h))
        send=find(lambda x:'send20:6AB' in x['events'],first6end) if t=='6B' else 0
        roll=find(lambda x:send<=int(x['frame'])<send+12 and x['daimon_act']=='51') if send else 0
        throw=find(lambda x:'send20:punish' in x['events'] and roll<int(x['frame'])<roll+46) if roll else 0
        success=int(throw>0 and int(z['new_grab'])+int(z['start'])-1>=throw and int(z['new_damage_throw'])==1)
        before=orows[i][int(z['start'])-2]
        s0=int(before['kyo_x'])-int(before['daimon_x'])
        cross=find(lambda x:(int(x['kyo_x'])-int(x['daimon_x']))*s0<0 and int(x['frame'])>=roll and (not throw or int(x['frame'])<throw) and int(x['frame'])<roll+46 and int(x['daimon_act'])!=155) if roll else 0
        def life(r):return int(r['daimon_hp'])
        def lost(dur):return life(before)-life(h[min(len(h),dur)-1])
        original=orows[i][int(z['start'])-1:]
        def stuffed(seq):return sum(1 for a,b in zip([before]+seq,seq[:16]) if life(a)>life(b) and b['daimon_act']=='80' and b['kyo_act']=='97' and b['action'] in ('block_2a','block_2a_stop'))
        assert stuffed(original)==int(z['old_jab_stuffed']) and stuffed(h)==int(z['new_jab_stuffed'])
        z.update(wall=wall,send_ab=send,act51=roll,cross_after_ab=cross,punish=throw,punish_damage=success,
                 new_jab=int(any(r['action']=='block_2a' for r in h[:16])),old_loss16=life(before)-life(original[min(16,len(original))-1]),new_loss16=lost(16))
    save(R/'human_points.csv',branch)
    data={}
    for group,x in [('all',[r for r in branch if r['kind']=='6B']),('late',[r for r in branch if r['kind']=='6B' and int(r['round'])>=23]),('wall',[r for r in branch if r['kind']=='6B' and int(r['round'])>=23 and r['wall']==1]),('jab',[r for r in branch if r['kind']=='jab']),('badjab',[r for r in branch if r['kind']=='jab' and int(r['old_jab_stuffed'])]),('throw',[r for r in branch if r['kind']=='throw'])]:
        record={'n':len(x)}
        for k in ['old_loss6','new_loss6','old_loss16','new_loss16','old_loss30','new_loss30','old_dealt30','new_dealt30','old_jab_stuffed','new_jab_stuffed']:
            record[k]=nsum(x,k);record[k+'_n']=count(x,k)
        for k in 'old_grab old_miss new_grab new_miss send_ab act51 cross_after_ab punish punish_damage new_jab'.split():record[k]=count(x,k)
        record.update(saved=sum(int(z['old_loss6'])>0 and int(z['new_loss6'])==0 for z in x),
                      lost=sum(int(z['old_loss6'])==0 and int(z['new_loss6'])>0 for z in x),
                      retained=sum(z['act']=='155' and int(z['new_grab'])>0 for z in x),
                      repeat_miss=sum(z['act']=='194' and int(z['new_miss'])>0 for z in x),
                      lost_on_roll=sum(z['act51']>0 and int(z['new_loss6'])>0 for z in x),
                      punish_miss=sum(z['punish']>0 and int(z['new_miss'])>0 for z in x))
        data[group]=record
    data['continuous']={k:nsum(cont,k) for k in 'compared n6 hurt6 loss6 jab stuffed grab miss picks observed adapted ab heavy punish'.split()}
    data['continuous']['eof']=sum(z['stopped_at']=='input_eof' for z in cont)
    (R/'human_stats.json').write_text(json.dumps(data,indent=2))
    for k in ['late','jab','throw','continuous']:print(k,data[k])
if __name__=='__main__':summary()
