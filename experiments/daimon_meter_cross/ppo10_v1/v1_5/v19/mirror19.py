"""Counterbalance physical left/right within each seat by a pretrial empty jump."""
from pathlib import Path
path=Path(__file__).resolve().parent/'stack19.py'
source=path.read_text(encoding='utf-8')
marker="base=tmp/'start.state';c.save(base)"
assert source.count(marker)==1
source=source.replace("f'stack-","f'mirror-").replace(marker,"""origin=face(p,d)
                for _ in range(88):
                    d,p=pair()
                    if abs(d.x-p.x)<=42:break
                    drive(orient(128,origin),0)
                for j in range(75):drive(orient(144,origin) if j<9 else 0,0)
                d,p=pair()
                assert face(p,d)==-origin and d.hp==p.hp==103,(ch,ex,side,d.animation,p.animation,d.x,p.x)
                base=tmp/'start.state';c.save(base)""")
source=source.replace("s0=face(p,d);c.save(ready)","s0=face(p,d);assert s0==-origin;c.save(ready)")
exec(compile(source,str(path),'exec'))
