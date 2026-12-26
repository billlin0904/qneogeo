"""Scripted independent train and validation openings. No use of evaluation traces."""
import engine18
from engine18 import *
from options20 import ROOT,tables,Response,facts,context,COLS,ROWS
import re
from collections import Counter

def selected(ch,ex):
    choices=Counter()
    for tag in ('scan','timing','extra'):
        path=ROOT.parent/'v18/results'/f'{tag}-{ch:02d}-{ex}.csv'
        for z in csv.DictReader(path.open()):
            act=int(z['act']);name=z['source'].replace('hold','').replace('pre','')
            if int(z['stage'])>1 and re.fullmatch('[123456]+[ABCD]',name) and len(name)<=6:
                choices[name]+=1
    return list(dict.fromkeys(['6B','3D','5B','5D','6A']+[k for k,_ in choices.most_common(3)]))
def opening(name,sign):
    masks={'1':96,'2':32,'3':160,'4':64,'5':0,'6':128}
    cmd=[orient(masks[v],sign) for v in name[:-1] for _ in range(2)]
    return cmd[:-1]+[cmd[-1]|dict(A=1,B=256,C=2,D=512)[name[-1]]]*5
def response(n,col,s):
    if n<0:return 0
    if col=='low':return 32|(256 if n%6<2 else 0)
    if col=='pressure':return orient(128,s)|(256 if n%9<3 else 0)
    if col=='jump':return orient(144,s) if n%31<3 else 512 if 12<=n%31<16 else 0
    return orient(96,s)
def main_grid(c,r,net,neutral):
    tag=sys.argv[1];idx,w=map(int,sys.argv[2:])
    tmp=Path(engine18.tmp);train=tag=='train'
    start=108 if train else 132
    for ch,ex in roster[idx::w]:
        file=ROOT/tag/f'{ch:02d}-{ex}.csv'
        if file.exists():continue
        with file.with_suffix('.part').open('w',newline='') as out:
            wr=csv.writer(out);wr.writerow('ch ex side lag gap src act ctx level first last multi row col loss dealt roll heavy grab miss cross hp_end opp_end utility'.split())
            for side in (0,1):
                sign=1-2*side;db=0x8100+512*side
                def step(x,z):c.step(z,x) if side else c.step(x,z)
                def pair():return fighters(r)[::sign]
                for lag in range(start,start+12):
                    setup(c,r,side,lag,ch,ex)
                    r[0x8471-side*512]=1-side
                    for _ in range(66):step(0,0)
                    d,p=pair()
                    if d.hp==p.hp==103 and d.animation<25 and (p.animation<25 or p.animation==79):break
                else:raise RuntimeError(('intro',side,ch,ex))
                anchor=tmp/'anchor.state';st=tmp/'ready.state';pre=tmp/'pre.state'
                c.save(anchor)
                for target in ((58,97,118) if train else (69,104)):
                    c.load(anchor)
                    for it in range(120):
                        d,p=pair();gap=abs(d.x-p.x)
                        if abs(gap-target)<=3:break
                        step(orient(128 if gap>target else 64,1 if p.x>d.x else -1),0)
                    for _ in range(18):step(0,0)
                    c.save(st);seen=set()
                    for src in selected(ch,ex):
                        c.load(st);d,p=pair()
                        if min(d.hp,p.hp)<103:continue
                        s=1 if d.x<p.x else -1
                        for m in opening(src,-s)+[0]*6:
                            step(0,m);d,p=pair()
                            if 80<=p.animation<250:break
                        act=p.animation;spec=tables().get((ch,ex,act))
                        if not spec or act in seen or min(p.hp,d.hp)<103:continue
                        seen.add(act)
                        gap=abs(p.x-d.x);ctx=context(spec,gap);lev,first,last,multi=facts(spec)
                        c.save(pre)
                        for row in ROWS:
                            for col in COLS:
                                c.load(pre);d,p=pair();branch=Response(row,ch,ex,act,spec)
                                grab=miss=roll=heavy=cross=0;h=k=104;prev=104
                                for n in range(1,221):
                                    face_now=1 if d.x<p.x else -1
                                    if branch:
                                        x=branch.step(d.animation,p.animation,abs(p.x-d.x),face_now,h<prev,r[db+0x125],r[db+0xe2])
                                        if x is None:branch=None
                                    if not branch:x=orient(96,face_now)
                                    step(x,response(n-(26 if train else 22),col,-face_now))
                                    d,p=pair();prev=h;h,k=read_life(r)[::-sign]
                                    grab|=int(d.animation==155 and 400<=p.animation<500)
                                    miss|=int(d.animation==194)
                                    roll|=int(d.animation==51);heavy|=int(d.animation==135)
                                    if not grab and (d.x-p.x)*s>1:cross=1
                                    if min(h,k)==0 or (n>=92 and (not grab or d.animation!=155)):break
                                u=max(0,min(1,.5+(h-k+2*cross-5*miss)/104))
                                wr.writerow([ch,ex,side,lag,gap,src,act,ctx,lev,first,last,int(multi),row,col,104-h,104-k,roll,heavy,grab,miss,cross,h,k,u])
        file.with_suffix('.part').replace(file)
        print(tag,ch,ex,flush=True)
if __name__=='__main__':launch(main_grid)
