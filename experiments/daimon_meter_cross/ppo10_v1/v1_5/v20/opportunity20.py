"""Describe the first effective delta only. Multiple interventions may follow within the window."""
from humanstats20 import B,R,read,save,nsum,count
from collections import defaultdict
import gzip
def scan(lines,j):
    first=lines[j-1].split(b',',13) if j else None
    prev=int(first[5]) if first else -1
    grab=miss=jab=stuffed=0
    hp=int(first[3]) if first else 104
    for r in lines[j:j+26]:
        a=r.split(b',',13)
        d=int(a[5]);p=int(a[6])
        if d!=prev and d==155:grab=1
        if d!=prev and d==194:miss=1
        if a[2]==b'block_2a':jab=1
        if a[2] in (b'block_2a',b'block_2a_stop') and hp>int(a[3]) and d==80:stuffed=1
        hp=int(a[3]);prev=d
    return dict(grab=grab,miss=miss,jab=jab,stuffed=stuffed)
def inspect():
    games=read(R/'games.csv');pts=[];groups=defaultdict(list)
    for z in games:
        if not int(z['first']):continue
        name=f"{int(z['id']):04d}.csv.gz"
        j=int(z['first'])-1
        y=gzip.decompress((B/'runs'/name).read_bytes()).splitlines()[1:]
        x=gzip.decompress((B.parent/'v19/runs'/name).read_bytes()).splitlines()[1:]
        event=y[j]
        old=y[j-1].split(b',',13) if j else None
        g=abs(int(old[7])-int(old[8])) if old else -1
        if b'stop20:' in event:cat='brake'
        elif b'skip20:' in event:cat='skip'
        elif z['a20']=='v20_continue':cat='delay'
        elif z['a20'].startswith('v20_'):cat=z['a20'][4:]
        else:cat='other'
        r=dict(id=z['id'],ch=z['cpu'],ex=z['ex'],side=z['side'],frame=j+1,group=cat,gap=g,pre_act=z['first_p'],old_action=z['a19'],new_action=z['a20'],
               delta=int(z['outcome']=='W')-int(z['v19']=='W'),old_loss=int(z['old_loss']),new_loss=int(z['new_loss']),
               old_deal=int(z['old_deal']),new_deal=int(z['new_deal']))
        for label,part in [('old',x),('new',y)]:
            r.update({label+'_'+k:v for k,v in scan(part,j).items()})
        pts.append(r);groups[cat].append(r)
        if cat=='brake':groups['brake_'+('close' if g<=65 else 'medium' if g<=86 else 'far')].append(r)
    save(R/'first_points.csv',pts)
    out=[]
    for group,rows in sorted(groups.items()):
        out.append(dict(group=group,n=len(rows),**{k:nsum(rows,k) for k in 'delta old_grab new_grab old_miss new_miss old_jab new_jab old_stuffed new_stuffed old_loss new_loss old_deal new_deal'.split()}))
    save(R/'opportunities.csv',out)
    print('first actual button divergences',len(pts))
if __name__=='__main__':inspect()
