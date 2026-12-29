"""Start from the recorded AES menu and recover guard contacts for offline tests."""
import json,sys,csv
from pathlib import Path
from review_guard import Match,inputs,replay,measure,ROOT
from lab import signed
sys.path.insert(0,str(ROOT.parent/'chizuru/v03'))
from after_guard import impact,GUARD_STUN,routine

def recover(src,out):
    meta,games,rows=inputs(src)
    out.mkdir(parents=True)
    index=[]
    with Match(False) as m:
        for z in replay(m,meta,rows):
            f=z['round_frame']
            if f==1:
                contact=None
                seen=False
            touched=impact(m.r,m.me)
            if touched and not seen:
                contact=dict(game=z['round'],who=z['who'],cpu=z['cpu'],block=f,
                    origin=z['opp_act'],contact_gap=z['gap'],defense=hex(routine(m.r,m.me)))
                m.c.save(out/f"{z['round']}_{f}.state")
                index.append(contact)
            seen=touched
            if contact and f-contact['block']<=52 and routine(m.r,m.me)==GUARD_STUN:
                rc=signed(m.r,m.me+0xd2)
                if 2<=rc<=4 and not any(0<m.r[b+0x125]<128 for b in (m.me,m.them)):
                    i=z['frame']
                    contact.update(send=f+1,rc=rc,act=z['opp_act'],gap=z['gap'],
                        dx=z['gap']-rows[i-1]['gap'],height=signed(m.r,m.me+38)-signed(m.r,m.them+38),
                        other_rc=signed(m.r,m.them+0xd2),other_flag=m.r[m.them+0xe2],
                        other_state=hex(routine(m.r,m.them)))
                    contact=None
    with (out/'index.json').open('x',encoding='utf8') as stream:
        json.dump(index,stream,indent=1)
    print('verified',len(rows)-1,'frames',len(index),'contacts',sum('send' in e for e in index),'windows')
if __name__=='__main__':recover(*map(Path,sys.argv[1:]))
