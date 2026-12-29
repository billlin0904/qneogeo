from lab import *
import csv,json,collections
def combo():
    return [288]*4+[32]*7+[33]*6+[32]*4
def scan(dest):
    games=data()
    with lab() as c,dest.open('x',newline='') as f:
        w=csv.writer(f)
        w.writerow('round action delay guard first gap taken dealt grab peak incoming trace'.split())
        for n,tape in games.items():
            contact=next(int(r['frame']) for r in tape if int(r['iori_hp'])<104)
            c.load(LATE/f'{99+n}.state')
            for frame,row in enumerate(tape,1):
                d,i=fb.fighters(c.ram())
                if frame==contact+1:
                    assert d.animation==123 and i.routine in (0x1D130,0x1D154) and i.contact_flags&96==32
                if frame>contact+1 and i.routine in AntiAirOniyaki.ready_routines and i.hitstop<=0 and abs(d.y-i.y)<=5:break
                c.step(int(row['daimon_pad']),high(d,i,int(row['iori_pad'])))
            assert frame<contact+50
            state=dest.parent/f'{n}_guard.state'
            c.save(state)
            back=fb.guard(i,d)&~32
            front=back^192
            gap=abs(i.x-d.x)
            for name,p in dict(original=[],back=[back]*21,jump=[16]*4+[0]*7+[2]*4,back_jump=[back|16]*4+[0]*7+[2]*3,
                               low=combo(),jab=[33]*6,close=[2]*6,dp=[front,front,32,32,front|32,front|32|2]*1+[front|32|2]*4).items():
                for delay in ([0] if name in ('original','back') else [0,2,4,6]):
                    c.load(state);d,i=fb.fighters(c.ram());trace=[];last=None;grab=0;peak=0;incoming=[]
                    for t in range(frame,contact+86):
                        x,y=[int(tape[t-1][k]) for k in ('daimon_pad','iori_pad')]
                        j=t-frame-delay
                        y=high(d,i,y)
                        if name!='original':y=back|32 if j<0 else p[j] if j<len(p) else y
                        c.step(x,y)
                        r=c.ram();d,i=fb.fighters(r)
                        if d.animation in (155,156,169,178) and 400<=i.animation<500:grab=1
                        if (i.animation,d.animation)!=last:
                            if t-frame<48:trace.append([t-frame,i.animation,d.animation,abs(d.x-i.x),life(d),life(i)])
                            last=i.animation,d.animation
                        if life(i)<104 and not incoming:incoming=[t,d.animation,i.animation]
                        if life(d)<104:peak=max(peak,r[0x82b1])
                    w.writerow([n,name,delay,contact,frame,gap,104-life(i),104-life(d),grab,peak,str(incoming),json.dumps(trace,separators=(',',':'))])
            f.flush()
if __name__=='__main__':scan(HERE/'guard_scan.csv')
