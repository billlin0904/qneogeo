"""Check whether 6AB or 214D can convert to Tenchi in the 77 late attacks."""
from kyoh40 import *
def follow(c,r,file,j,rows,arm):
    c.load(file);ports(c)
    p,d=fighters(r)
    base=basic(r,p,d)
    assert base==rows[j][2]
    side=face(p,d)
    buf=[];roll=cross=ukemi=0;sent=grab=land=miss=0;when=0
    gap=damage=cost=0;stock=base[7];life=base[0]
    fall=0;end=0
    for k,(x,z,_,_) in enumerate(rows[j+1:j+221],1):
        s=face(p,d);m=orient(64,s)
        if (not when and k>(8 if arm=='AB8' else 0) and k<=21 and p.animation==236 and d.animation in FREE
            and r[0x8425] in (0,255) and r[0x83e2]&96==0 and d.hp==base[1]):
            when=k;buf=keys(arm,s)
        if (when and not sent and (27<=k-when<=43 if arm=='AB8' else k-when<=60) and
            d.animation in (0,1,2,24,29,35) and abs(p.x-d.x)<=66 and p.animation==236 and
            (roll or ukemi) and d.hp==base[1]):
            buf=keys('632146C',s);sent=k;gap=abs(p.x-d.x)
        if buf:m=buf.pop(0)
        c.step(x,m);p,d=fighters(r)
        hp,me=basic(r,p,d)[:2]
        if not roll and d.animation==51:roll=k
        if not ukemi and d.animation==135:ukemi=k
        if (roll or ukemi) and not cross and face(p,d)!=side and abs(p.x-d.x)>1:cross=k
        if r[0x84e2]<stock:cost+=stock-r[0x84e2]
        stock=r[0x84e2]
        if not end and p.animation!=236:end=k
        if not fall and me<base[1]:fall=k
        if sent and not grab and d.animation==155 and p.animation in (416,424,425,426):grab=k
        if sent and not miss and d.animation==194:miss=k
        if sent and d.animation==155 and hp<life:
            land=k;damage+=life-hp
        life=hp
        if not min(hp,me) or (k>=90 and (not grab or d.animation!=155)):break
    return [arm,when,roll,ukemi,cross,sent,gap,grab,miss,land,damage,k,fall,cost,end]
def main():
    with TemporaryDirectory() as tmp,client(tmp) as c,(dst/'follow.csv').open('w',newline='') as f:
        ports(c);c.load(src/'opening.state');r=memory(c);file=Path(tmp)/'point.state'
        w=csv.writer(f);w.writerow('round frame arm when roll ukemi cross throw_at throw_gap grab_at miss_at loss_at throw_damage frames enemy_hit_at cost end6'.split())
        for i in range(23,41):
            rows=read(i)
            c.load(src/'opening.state');ports(c)
            for _ in range(3):c.step(0,0)
            for j,(x,z,expect,_) in enumerate(rows):
                c.step(x,z);p,d=fighters(r)
                assert basic(r,p,d)==expect
                if p.animation==236 and rows[j-1][2][2]!=236:
                    c.save(file)
                    for arm in ('AB8','214D'):w.writerow([i,j+1,*follow(c,r,file,j,rows,arm)])
                    c.load(file);ports(c)
            f.flush()
        print('FOLLOW OK')
if __name__=='__main__':main()
