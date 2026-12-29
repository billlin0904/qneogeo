from common import *
from collections import Counter
from statistics import mean
import terminals as farm
import calibration_v3 as cal
def audit(kind,arm):
    rows=load(arm,kind)
    for mode in (('early_throw','throw','yuri') if arm=='normal' else ('ab_dash',)):
        for k in ('stand','crouch','jab','dp_c','back_roll'):
            if (mode in ('early_throw','throw') and k=='back_roll') or (mode=='ab_dash' and k!='back_roll'):continue
            zs=[x for x in rows if x['reply']==k and x['mode']==mode]
            if not zs:continue
            print(kind,arm,mode,k,len(zs),sum(x['executed'] for x in zs),sum(x['crossed'] for x in zs),round(mean(x['dealt'] for x in zs),2),round(mean(x['taken'] for x in zs),2))
    roll=[cal.chase(z) for z in rows if z['observed']=='back_roll' and z['mode']!='reference']
    print(kind,arm,'actual BR',Counter('five' if z['full'] and z['forward_a'] else 'four' if z['full'] else 'ko' if z['early'] else 'interrupted' if z['near'] else 'other' for z in roll))
    print('ACT BR by mode',Counter((z['mode'],z['near']) for z in roll))
    if kind=='dev':
        cached=Counter()
        for h in farm.matrix_jobs(arm,kind):
            dest=farm.respath('matrix',h)
            cached[str(dest.parents[2].name)]+=1
        print(cached)
if __name__=='__main__':
    for kind in sys.argv[1:]:
        for arm in ('normal','ab'):
            if (ROOT/arm/(kind+'_branches.csv')).exists():audit(kind,arm)
