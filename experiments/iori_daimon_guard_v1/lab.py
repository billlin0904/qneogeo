"""Reproduce the original 10 P1 Daimon vs P2 Iori game starts with both controllers off."""
from pathlib import Path
from contextlib import contextmanager
import sys,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'iori_board_handoff_01'))
import check as ref
from check import fb,life,LATE,AntiAirOniyaki
@contextmanager
def lab():
    conf=ref.read(ref.MANIFEST)
    with tempfile.TemporaryDirectory() as td, ref.FbneoClient(ref.DLL,conf['core']['path'],conf['rom']['path'],conf['system_dir'],td) as c:
        yield c
def data():return ref.rounds(LATE,ref.versions()[0])
def high(d,i,p):
    if (d.animation==123 and d.routine==0x14704 and abs(d.x-i.x)<=105
            and p in (96,160) and i.routine in AntiAirOniyaki.ready_routines and i.hitstop<=0):
        return fb.guard(i,d)&~32
    return p
if __name__=='__main__':
    tape=data()[1]
    with lab() as c:
        c.load(LATE/'100.state')
        for f,row in enumerate(tape[:127],1):
            d,i=fb.fighters(c.ram())
            x=int(row['daimon_pad']);orig=int(row['iori_pad'])
            y=high(d,i,orig)
            if 44<=f<=83 or f in [90,100,119]:
                print(f,x,y,abs(d.x-i.x),d.animation,d.y,d.hitstop,hex(d.routine),i.animation,i.y,i.hitstop,hex(i.routine),i.contact_flags&96,i.reaction_counter)
            c.step(x,y)
