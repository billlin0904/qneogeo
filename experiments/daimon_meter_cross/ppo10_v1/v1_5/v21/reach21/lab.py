"""FBNeo Chizuru matchup. All inputs are relative to the actual facing."""
import sys, csv, hashlib, itertools, json, collections
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'punish'))
from scan import eng, fighters, now, command, orient, cols, read_life
SRC=ROOT.parent/'show/counter21-20261227-042004'
def write(name,rows):
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def sign(r):
    a,b=fighters(r)
    return 1 if b.x>a.x else -1
def gap(r):
    a,b=fighters(r)
    return abs(b.x-a.x)
def save(c,r,key):
    path=Path(eng.tmp)/(key+'.state')
    c.save(path)
    return path,hashlib.sha256(bytes(r)).hexdigest()
def restore(c,r,snap):
    c.load(snap[0])
    assert hashlib.sha256(bytes(r)).hexdigest()==snap[1]
def neutral(c,r):
    c.load(SRC/'150.state')
    assert (r[0x8170],r[0x8370],r[0x8471])==(2,15,129)
    r[0x8471]=1
    for i in range(70):c.step(0,0)
    assert read_life(r)==[104,104]
    return save(c,r,'root')
def approach(c,r,root,g):
    restore(c,r,root)
    for j in range(90):
        if abs(gap(r)-g)<=1:break
        c.step(orient(128 if gap(r)>g else 64,sign(r)),0)
    for j in range(20):c.step(0,0)
    assert abs(gap(r)-g)<=4,(g,gap(r))
    return save(c,r,'standing')
def input2(cmd,s):
    if cmd=='idle': return []
    btn={'A':1,'B':256,'C':2,'D':512}[cmd[-1]]
    keys=[orient({'1':96,'2':32,'3':160,'4':64,'5':0,'6':128}[q],-s) for q in cmd[:-1] for _ in range(2)]
    return keys[:-1]+[keys[-1]|btn]*3
def play(c,r,mode='cpu',hold=1,delay=0,holdback=96,length=88,trace=False,script=None):
    """delay counts prior guard frames. Reply starts immediately in manual forks."""
    s=sign(r)
    attack=list(command('stump','C',s,hold=hold,press=4 if hold==2 else 3)) if hold else []
    seq=[orient(holdback,s)]*delay+attack
    if mode!='cpu':r[0x8471]=1
    dx=gap(r)
    own,opp,*_=now(r)
    output=[];cast=grip=dealt=lost=grabdist=firsthit=0
    dact=pact=blocked=connect=hit_at=pre_gap=0
    last=dx
    for j in range(1,length+1):
        x=seq[j-1] if j<=len(seq) else orient(96,s)
        y=script[j-1] if script and j<=len(script) else orient({'cpu':0,'idle':0,'SG':64,'CG':96,'jump':16,'A':int(j%2==1),'AB':257*int(j%2==1)}[mode],-s)
        c.step(x,y)
        assert r[0x8471]==(129 if mode=='cpu' else 1)
        a,b,d,p,u,v,stop,flag=now(r)
        if trace:output.append((j,x,y,a,b,d,p,abs(u-v),u,v,flag,r[0x83e2]&96))
        if d==140 and not cast:cast=j
        if cast and d in (140,141) and r[0x83e2]&96==32 and 26<=p<=38 and not blocked:blocked=j
        if cast and d==140 and r[0x83e2]&96==96 and not connect:connect=j;pre_gap=last
        last=abs(u-v)
        if d==142 and p==426 and not grip:grip=j;grabdist=abs(u-v)
        if a<own and not firsthit:firsthit=j;dact=d;pact=p
        if grip and d==142 and b<opp and not dealt:
            dealt=opp-b;lost=own-a;hit_at=j
            if not trace:break
        if not trace and (j>=delay+50 and not grip or min(a,b)==0): break
    z=dict(gap=dx,hold=hold,delay=delay,reply=mode,cast=cast,grip=grip,damage_frame=hit_at,block=blocked,connect=connect,pre_gap=pre_gap,
           damage=dealt,lost=lost if dealt else own-a,clean=int(dealt>0 and not lost),first_loss=firsthit,d_act_loss=dact,p_act_loss=pact,grip_gap=grabdist)
    return z,output
def initial(c,r,net,neutral_net):
    ref=neutral(c,r);out=[]
    for target in (55,75,90,105,120,135,150,165):
        point=approach(c,r,ref,target)
        for cmd in ('idle','5C','5D','236A','236C','214A','214C','63214A','63214B','63214C','63214D','623A','623C','236236A','236236C'):
            restore(c,r,point)
            masks=input2(cmd,sign(r))
            log=[]
            for i in range(86):
                c.step(96,masks[i] if i<len(masks) else 0)
                a,b,d,p,u,v,stop,flag=now(r)
                log.append((p,abs(u-v),v))
            chain=' '.join(str(p) for p,g in itertools.groupby(e[0] for e in log) if p>=80)
            restore(c,r,point)
            result,seq=play(c,r,'SG',script=masks,trace=True)
            out.append(dict(target=target,cmd=cmd,act=chain,advance=log[0][2]-min(t[2] for t in log),**result))
        print('base',target,gap(r),flush=True)
    write('mapping.csv',out)
if __name__=='__main__':eng.launch(initial)
