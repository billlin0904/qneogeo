"""Protect prior artifacts and the exact live stack used for this comparison."""
import sys,hashlib
from pathlib import Path
B=Path(__file__).resolve().parent
R=B/'results'
V20=B.parent/'v20'
V19=B.parent/'v19'
for p in (B.parent/'v18',V19,V20):
    if str(p) not in sys.path:sys.path.append(str(p))
import freeze20
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def baseline():
    freeze20.check()
    lines=(V20/'results/artifacts.sha256').read_text().splitlines()
    for line in lines:
        sha,k=line.split('  ',1)
        assert digest(V20/k)==sha,k
    print('v2.0 artifacts',len(lines),'OK',flush=True)
def freeze():
    baseline()
    assert not list((B/'runs').glob('*.json'))
    files=[B/x for x in 'live21.py plan.md human21.py human_test21.py shadow21.py test21.py bench21.py pool21.py play21.py run.ps1 start.ps1 freeze21.py'.split()]
    files += [V20/'results/artifacts.sha256',V20/'results/frozen.txt',V20/'game20.json',V20/'ppo20.pt']
    with (R/'frozen.txt').open('x') as f:
        for p in files:f.write(digest(p)+'  '+p.relative_to(B.parent).as_posix()+'\n')
def check():
    baseline()
    for line in (R/'frozen.txt').read_text().splitlines():
        sha,k=line.split('  ',1)
        assert digest(B.parent/k)==sha,k
    print('v2.1 frozen',digest(R/'frozen.txt'),flush=True)
if __name__=='__main__':
    if '--freeze' in sys.argv:freeze()
    check()
