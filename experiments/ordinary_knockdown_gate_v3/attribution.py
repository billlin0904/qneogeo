"""Development-only attribution, no reuse of holdout scores for selection."""
from report import *
import stats_v3 as st

def main():
    verify()
    out=[]
    for arm in ARM:
        d=ROOT/arm
        old=read(PREV/arm/'dev_gate.json')
        new=read(d/'dev_gate.json')
        p=read(d/'policy.json')
        actions=p['options']
        ids=[a['family'] for a in new['per_family']]
        ci=np.random.default_rng(980620).integers(0,len(ids),(5000,len(ids)))
        def frame(root):
            cube=np.zeros((len(ids),len(actions)+1,10))
            counts=np.zeros_like(cube)
            data=get(root/arm/'dev_scores.csv')
            for x in data:
                i,j,k=ids.index(x['family']),(['reference']+actions).index(x['mode']),COLS.index(x['reply'])
                cube[i,j,k]+=float(x['score'])/8
                counts[i,j,k]+=1
            return cube[:,np.all(counts==8,axis=(0,2))]
        def analyze(txt,a):
            w=st.solve(a[:,1:,:8].mean(0))
            result=st.stage2(a[:,1:],a[:,0],ids)
            b=result['comparisons']['C-B']
            c=result['arms']['C']
            print(arm,txt,'uniform',result['arms']['B']['mean_family_floor'],'C',c['mean_family_floor'],'C-B',gain(b),b['improved'])
            out.append(dict(arm=arm,variant=txt,actions=len(w),floor=float(min(w@a[:,1:,:8].mean(0))),mean_B=result['arms']['B']['mean_family_floor'],mean_C=c['mean_family_floor'],vs_uniform=b['gain'],lower=b['ci'][0],upper=b['ci'][1],improved=b['improved'],weights=w.tolist()))
            return result
        d0=frame(PREV)
        d3=frame(ROOT)
        fixed=d3[:,:d0.shape[1]]
        for i in range(10):print('different cells',COLS[i],np.count_nonzero(fixed[:,:,i]!=d0[:,:,i])) if np.any(fixed[:,:,i]!=d0[:,:,i]) else None
        analyze('v2',d0)
        if arm=='normal':analyze('v3_without_early_throw',fixed)
        analyze('v3',d3)
        col_scores=np.array(p['weights'])@p['matrix']
        print('binding responses',[COLS[i] for i,val in enumerate(col_scores) if val-min(col_scores)<=1e-7])
        print('done',arm,flush=True)
    put(ROOT/'development_attribution.csv',out)
if __name__=='__main__':main()
