"""A single continuous Level 8 AES campaign. No loads, continues, CPU writes or retries."""
import csv,subprocess as sp,sys
import cv2
from policy import *
from panel import render,enemy
SEED=981599
MENU='ua_rrrrrddda_ua_dddda_dda__a__a_rrrrrrd_a'

def menu(keys=MENU):
    start=[0]*2+[8]*10+[0]*91
    for key in keys:
        start+=([0]*70 if key=='_' else [dict(u=16,d=32,r=128,l=64,a=1,b=256)[key]]*4+[0]*12)
    return start

def encode(path):
    return sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n',
        '-f','rawvideo','-s','1280x720','-pix_fmt','bgr24','-r','60','-i','pipe:0',
        '-an','-c:v','libx264','-threads','5','-preset','veryfast','-crf','17',
        '-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=sp.PIPE)

def load_policy(base):
    verified=catalogue(base/'check')
    torch.set_num_threads(1)
    net=Net()
    model=base/'model/chizuru_ppo.pt'
    data=torch.load(model,map_location='cpu',weights_only=True)
    assert data['actions']==NAMES and data['iter']==64
    assert data['table']==digest(base/'check/verified.json')
    assert data['policy']==digest(ROOT/'policy.py')
    net.load_state_dict(data['model'])
    net.eval()
    torch.manual_seed(SEED)
    return net,verified,model

def challenge(base):
    net,verified,model=load_policy(base)
    dest=base/'challenge'
    # Initialization can fail before the first input. Never restart a played attempt.
    with Match(True) as m:
        dest.mkdir(exist_ok=False)
        m.side=0;m.me=0x8100;m.them=0x8300
        r=m.r
        for _ in range(1098):m.c.step(0,0)
        vid=encode(dest/'Chizuru-Level8.mp4')
        marks={len(menu(MENU[:12])):'two_points',len(menu(MENU[:16])):'expert',len(menu(MENU[:24])):'single',len(menu(MENU[:-1])):'chizuru'}
        start=menu()
        running=finished=False
        stage=F=wait=last_end=wins=losses=peak=supers=0
        cpu=-1
        points=[0,0]
        h=p=-1
        stock=combo=0
        status='選單與選角'
        action='準備中'
        top=()
        rounds=[]
        next_stage=True
        (dest/'manifest.json').write_text(json.dumps(dict(model_sha256=digest(model),seed=SEED,menu=MENU,
            intro=1098,level=8,points=2,slot=1,source={k:digest(ROOT/k) for k in ['challenge.py','panel.py','policy.py','lab.py','options.py','train.py']},
            core=digest(json.loads(MANIFEST.read_bytes())['core']['path']),runtime=digest(HOME_DLL)),indent=2))
        try:
            with (dest/'frames.csv').open('x',newline='',encoding='utf8') as log:
                wr=csv.writer(log)
                wr.writerow('frame stage round round_frame cpu p1 p2 action new_decision hp opp_hp my_act opp_act gap meter combo super_count pts_1 pts_2 clock_bcd cancelled'.split())
                while not finished or wait>0:
                    if not running and not finished and wait<=0 and F>len(start)+300 and r[0xa83b]==96 and 0<r[0xa83a]<48 and r[0x8238]==r[0x8438]==103:
                        cpu=r[0x8370]
                        assert r[0x8170]==15 and r[0x8271]==0 and r[0x8471]==129
                        if next_stage:
                            stage+=1;points=[0,0];next_stage=False
                        else:assert cpu==rounds[-1]['cpu']
                        final=(r[0xa7eb],r[0xa85d],r[0xa85e],cpu)==(8,13,36,36)
                        driver=Driver(m,verified)
                        action='準備中';top=();status='實戰中';running=True
                        first=F+1
                        print('start',stage,points,cpu,F,flush=True)
                    k=start[F] if F<len(start) else 0
                    new=cancelled=False
                    active=running
                    if active:
                        previous=word(r,m.me+114)
                        meter_before=r[0x82e2]
                        driver.events.clear()
                        k=driver.poll()
                        cancelled='abort' in driver.events
                        if k is None:
                            i,_,_,probs=infer(net,driver.observe())
                            top=tuple((NAMES[j],round(float(probs[j])*100,1)) for j in probs.argsort()[::-1][:3] if probs[j]>0)
                            k=driver.choose(i);new=True
                            action=driver.name
                        done=driver.tick(k)
                    else:m.c.step(k,0)
                    F+=1
                    if active:
                        h,p,x,y,gap,combo,stock,*_=m.sample()
                        if x in (176,187) and x!=previous:supers+=1
                        peak=max(peak,combo)
                        if driver.frames>8500:raise RuntimeError('round did not end')
                        if done:
                            outcome='W' if h>p else 'L' if p>h else 'D'
                            if h>p:points[0]+=1;wins+=1
                            if h<p:points[1]+=1;losses+=1
                            next_stage=max(points)==2
                            finished=next_stage and (points[1]==2 or final)
                            running=False
                            wait=(530 if h>p else 265) if finished else 155
                            last_end=F
                            rounds.append(dict(stage=stage,round=len(rounds)+1,first=first,end=F,frames=driver.frames,
                                cpu=cpu,enemy=enemy(cpu),hp=h,enemy_hp=p,outcome=outcome,points=points.copy(),boss=final,
                                supers=supers,max_combo=peak))
                            (dest/'results.json').write_text(json.dumps(rounds,ensure_ascii=False,indent=2),encoding='utf8')
                            status=('全關通過' if h>p else '挑戰結束，沒有續關') if finished else ('過關' if next_stage else '回合結束')
                            print('end',stage,points,h,p,F,flush=True)
                    else:
                        wait-=1
                        if F-last_end>12000 and not finished:raise RuntimeError('No round detected')
                    wr.writerow([F,stage,len(rounds)+int(running),driver.frames if active else 0,cpu,k,0,action if active else '',
                        int(new),h,p,x if active else '',y if active else '',gap if active else '',stock,combo,supers,*points,r[0xa83b],int(cancelled)])
                    frame=render(m.c,stage,cpu,points,h,p,stock,action,top,combo,peak,supers,status,wins,losses)
                    vid.stdin.write(frame)
                    if F in marks:cv2.imwrite(str(dest/(marks[F]+'.png')),frame)
                    if active and (driver.frames==480 or done):
                        cv2.imwrite(str(dest/f'f{F:06}.png'),frame)
                    if F%240==0:log.flush()
        finally:
            vid.stdin.close()
            assert vid.wait()==0
        cv2.imwrite(str(dest/'last.png'),frame)
        print('stop',F,stage,points,flush=True)

if __name__=='__main__':challenge(Path(sys.argv[1]))
