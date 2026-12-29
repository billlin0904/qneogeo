"""P2 controller worker. Never receives P1's current choice."""
from dataclasses import dataclass
from pathlib import Path
import sys,struct
here=Path(__file__).resolve().parent
qneo=here.parents[1]
sys.path.insert(0,str(qneo/'experiments/daimon_meter_cross/ppo10_v1/v1_5/special'))
if sys.version_info[:2]==(3,10):
    sys.path.append(str(Path.home()/'AppData/Local/Programs/Python/Python310/Lib/site-packages'))
src=sys.stdin.buffer
out=sys.stdout.buffer
sys.stdout=sys.stderr
from iori_adapter import NativeIori

@dataclass
class Picture:
    data:bytes
    width:int
    height:int
    pitch:int

def main():
    player=NativeIori(Path(sys.argv[1]),int(sys.argv[2]),qneo,Path('F:/Source/KOF98-Vision-Lab'))
    from guard import Guard
    from ground import GroundGuard
    g=GroundGuard() if sys.argv[3]=='ground' else Guard()
    out.write(b'READY');out.flush()
    try:
        pad=0
        for frame in range(1,8502):
            hdr=src.read(6)
            if not hdr:break
            w,h,p=struct.unpack('<HHH',hdr)
            ram=src.read(65536)
            pic=Picture(src.read(h*p),w,h,p) if w else None
            if frame>1:player.after(ram,frame-1,pad,pic)
            if player.done:
                out.write(b'END!');out.flush();break
            proposal=player.choose(ram,frame)
            d,i=player.fighters(ram)
            pad=g.process(d,i,proposal)
            # after() validates the applied move, not an unused recommendation.
            player.pending=pad
            out.write(struct.pack('<HH16s',pad,proposal,g.note.encode()));out.flush()
    finally:
        player.close()
if __name__=='__main__':main()
