"""Repeat selected openings with recorded P1 up to the selected frame, and verify the resulting hit chains."""
from punish_forks import *
sys.path.insert(0,str(ROOT.parent/'chizuru/v03'))
from punish import ConfirmC
from iori_confirmed_rekka import CloseCRekka
# (round, block, pre-input branch, suggested C button).
CASES=[(1,417,438,441),(1,812,833,837),(1,1317,1338,1342),(1,2600,2621,2625),
       (1,2752,2773,2776),(1,3440,3461,3464),(4,399,416,419),(4,435,456,459),
       (5,878,899,902),(5,1125,1146,1149)]

def combo(m,save,n,cur,send,defense,rows,r0,late=False):
    m.c.load(save)
    r=m.r
    if defense!='cpu':r[0x8471]=1
    h0,b0=m.sample()[:2]
    b=b0
    steps=[]
    start=None
    wrong=[]
    control=None
    option=None
    if late:send=cur+40
    for f in range(cur+1,send+(33 if late else 137)):
        if f<send:
            if late:pad=0
            else:pad=rows[r0+f]['p1']
        elif n==5:
            if option is None:option=ConfirmC(m)
            pad=option.next(m) or 0
        else:
            pad=2 if f-send<2 else 0
            if n==1 and steps and steps[0][1]==98:
                age=f-steps[0][0]
                if 4<=age<9:pad=orient(mask('6A' if age==4 else '6'),m.face())
                for i,e in enumerate(CloseCRekka.rekka_edges,2):
                    if len(steps)>=i and e-6<=age<e+6:
                        pad=orient(mask('2' if age<e-3 else '1' if age<e else '4C' if age<e+4 else '4'),m.face())
        g=f-cur
        if defense=='cpu':d=0
        elif defense=='ab':d=mask('6AB') if g%2 else 0
        elif defense=='jab':d=mask('2A') if g%2 else 32
        elif defense=='up':d=mask('8')
        else:d=mask(defense)
        m.step(pad,orient(d,not m.face()))
        h,q,x,y,gap,cnt,*_=m.sample()
        if not late and f<send:
            z=rows[r0+f]
            if (h,q,x,y,gap)!=tuple(z[k] for k in ('hp','opp_hp','my_act','opp_act','gap')):wrong.append(f)
        if y in (0,1,2,21,22,23,24,45,46,47,48,49,50,51,52,53) and control is None:control=f
        if q<b:
            steps.append([f,x,b-q,cnt,y,gap,r[0x83e2]&96]);b=q
        if h<h0 or not q or not steps and f>=send+25 or n==4 and steps:break
    return dict(round=n,pivot=cur,send=send,defense=defense,control=control,late=late,prior_diff=wrong,loss=h0-h,damage=b0-b,events=steps,enemy_act=y,own_act=x)

def confirmed(src):
    dest=ROOT/'reviews'/src.name
    meta,games,rows=inputs(src)
    allrows=[]
    with Match(False) as m:
        todo={(n,f):b for n,b,f,s in CASES}
        for z in replay(m,meta,rows):
            k=z['round'],z['round_frame']
            if k in todo:m.c.save(m.dir/f'{k[0]}-{k[1]}.state')
        for n,b,f,s in CASES:
            path=m.dir/f'{n}-{f}.state'
            idx=games[n-1]['first']-1
            tr=[]
            for d in ('cpu','4','1','ab','jab','up'):
                z=combo(m,path,n,f,s,d,rows,idx)
                z['block']=b
                tr.append(z)
            print(n,b,s,tr[0]['events'],[q['damage'] for q in tr],[q['prior_diff'] for q in tr if q['prior_diff']],flush=True)
            allrows.extend(tr)
            for d in ('4','1','up','jab'):
                z=combo(m,path,n,f,s,d,rows,idx,True)
                z['block']=b
                allrows.append(z)
    (dest/'confirmed.json').write_text(json.dumps(allrows,indent=1),encoding='utf8')

if __name__=='__main__':confirmed(Path(sys.argv[1]))
