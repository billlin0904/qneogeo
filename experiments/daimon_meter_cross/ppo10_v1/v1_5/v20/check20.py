"""Out-of-sample scripted response comparison, before observing opponent preferences."""
import engine18
from train20 import *
from options20 import tables
import collections
def run():
    t.set_num_threads(1)
    rows=[]
    for k,m in load_cases('check'):
        ch,ex,side,lag,g,src,a,ctx,lev,first,last,multi=k
        key,z=table(ch,ex,a,ctx,lev)
        b=Band(z)
        pi,risk=mix(b,int(g),lev,int(first),int(last),int(multi))
        policy=[m[i].mean() for i in range(4)]
        q=m.mean(1)
        rows.append(dict(ch=ch,ex=ex,side=side,lag=lag,gap=g,src=src,act=a,level=lev,multi=int(multi),key=key,
                         exact=int(key[0].isdigit()),**dict(zip(ROWS,policy)),nash=b.n@q,combined=pi@q,risk=risk))
    with (ROOT/'results/heldout.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for s in (rows,[r for r in rows if r['multi']],[r for r in rows if r['level']=='mid']):
        print(len(s),'cases',len(set((r['ch'],r['ex']) for r in s)),'forms',sum(r['exact'] for r in s),'exact')
        print({label:round(100*float(np.mean([r[label] for r in s])),3) for label in (*ROWS,'nash','combined')})
    print('max risk',max(r['risk'] for r in rows))
if __name__=='__main__':run()
