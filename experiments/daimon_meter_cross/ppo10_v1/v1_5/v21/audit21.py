"""Verify every old and new trace and the first changed input of each paired comparison."""
from freeze21 import B,R,V19,V20,check
from audit18 import checked,FORMS
from audit20 import waits,stats,first_delta,window,PICK,OBS,SEND
from opportunity20 import scan
import csv,sys,json,re,time
from collections import Counter
from contextlib import ExitStack
def table(f):
    with f.open(encoding='utf-8-sig') as src:return list(csv.DictReader(src))
def fields(line):return line.split(b',',13)
PR=re.compile(rb'priority21:(\w+):(\d+):(\d+)')
def group(old,new):
    if b'priority21:' in new:return 'special'
    if b'stop20:' in old:return 'lift_brake'
    if b'skip20:' in old:return 'lift_skip'
    if b'stop20:' in new:return 'brake'
    if b'skip20:' in new:return 'skip'
    if b'delay20:' in new:return 'delay'
    if b'delay20:' in old:return 'lift_delay'
    if b'v20_' in new:return 'ground'
    return 'other'

def compare(i,key,a,b):
    j=first_delta(a,b)
    if j is None:return None
    old=fields(a[j]);new=fields(b[j])
    prev=fields(b[j-1]) if j else None
    g=abs(int(prev[7])-int(prev[8])) if prev else -1
    kind=group(a[j],b[j]);p=int(prev[6]) if prev else -1
    data=dict(id=i,baseline=key,frame=j+1,kind=kind,pre_act=p,gap=g,
          old_action=old[2].decode(),new_action=new[2].decode(),old_button=int(old[1]),new_button=int(new[1]))
    for label,rows in [('old',a),('new',b)]:
        d,u=window(rows,j)
        data[label+'_loss']=d;data[label+'_dealt']=u
        for k,v in scan(rows,j).items():data[label+'_'+k]=v
    return data

def report(i,refs,watch):
    path=B/'runs'/f'{i:04d}.json';rec=waits(path,watch)
    rep,k=divmod(i,102);idx,side=divmod(k,2)
    assert (rec['id'],rec['cpu'],rec['ex'],rec['side'],rec['lag'],rec['seed'])==(i,*FORMS[idx],side,rep+150,rep+170000)
    b=checked(path,rec);pre=dict(rec)
    pre['clock_end']=int(min(rec['hp'],rec['opp'])>0)
    pre.update(stats(b));changes=[]
    for version,base in [('v19',V19),('v20',V20)]:
        p=base/'runs'/path.name;old=waits(p,False)
        for k in ('id','cpu','ex','side','lag','seed','sha'):assert rec[k]==old[k],(i,k,version)
        for k,v in old.items():assert str(v)==refs[version][i][k],(i,k,version)
        a=checked(p,old);r=compare(i,version,a,b)
        if r:changes.append(r)
        pre[version]=old['outcome']
        pre[version+'_first']=r['frame'] if r else 0
        pre[version+'_clock_end']=int(min(old['hp'],old['opp'])>0)
        for k in ('frames','hp','opp','trace'):pre[version+'_'+k]=old[k]
        vstats=stats(a)
        for k,v in vstats.items():
            assert v==int(refs['v20'][i][('old_' if version=='v19' else '')+k])
            pre[version+'_'+k]=v
    report=[];c=Counter();obs=[]
    for j,line in enumerate(b):
        if b'20:' not in line and b'21:' not in line and b'censor20' not in line:continue
        if b'delay20:' in line:c['delay']+=1
        if b'censor20' in line:c['censor']+=1
        if SEND.search(line):c['sends']+=1
        o=OBS.search(line)
        if o:obs.append((i,j+1,o[1].decode(),int(o[2]),float(o[3])))
        m=PICK.search(line)
        if m:
            c['picks']+=1
            assert j and int(fields(b[j-1])[6])==int(m[1]) and float(m[6])<=.040001
        sp=PR.search(line)
        if not (sp or b'skip20:' in line or b'stop20:' in line):continue
        assert j
        prev=fields(b[j-1]);gap=abs(int(prev[7])-int(prev[8]))
        act=int(prev[6])
        if sp:
            assert (int(sp[2]),int(sp[3]))==(act,gap) and not m
            rec_owner=sp[1].decode();kind='priority'
        else:
            rec_owner='';kind='brake' if b'stop20:' in line else 'skip'
            assert gap>=87,(i,j+1,gap,kind)
        c[kind]+=1
        report.append((i,j+1,rec['cpu'],rec['ex'],side,kind,rec_owner,act,gap,fields(line)[2].decode()))
    for k in ('delay','censor','priority','skip','brake','picks','sends'):pre[k]=c[k]
    pre['observations']=len(obs)
    return pre,changes,report,obs

def main():
    check()
    refs={k:table(base/'results/games.csv') for k,base in [('v19',V19),('v20',V20)]}
    assert all(len(v)==5100 for v in refs.values())
    with ExitStack() as st:
        paths={k:st.enter_context((R/(k+'.part')).open('w',newline='')) for k in ('games','first_points','arbitration','observations')}
        ew=csv.writer(paths['arbitration']);ew.writerow('id frame cpu ex side kind owner act gap action'.split())
        ow=csv.writer(paths['observations']);ow.writerow('id frame col n lambda'.split())
        cw=None
        for i in range(5100):
            for trial in range(5):
                try:
                    data,changes,events,obs=report(i,refs,'--watch' in sys.argv)
                    break
                except PermissionError:
                    if trial==4:raise
                    time.sleep(.5)
            if i==0:gw=csv.DictWriter(paths['games'],fieldnames=list(data));gw.writeheader()
            gw.writerow(data)
            for x in changes:
                if cw is None:cw=csv.DictWriter(paths['first_points'],fieldnames=list(x));cw.writeheader()
                cw.writerow(x)
            ew.writerows(events);ow.writerows(obs)
            if i%102==101:
                for f in paths.values():f.flush()
                print('audited',i+1,flush=True)
    check()
    for k in paths:(R/(k+'.part')).replace(R/(k+'.csv'))
    print('ALL VERIFIED')
if __name__=='__main__':main()
