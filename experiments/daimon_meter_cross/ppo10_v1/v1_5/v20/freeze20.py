from pathlib import Path
import hashlib,sys
B=Path(__file__).resolve().parent
R=B/'results'
REF=B.parent/'v19'
sys.path[:0]=[str(B.parent/'v18'),str(REF)]
from audit19 import verify
def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def write():
    verify()
    assert not list((B/'runs').glob('*.json'))
    files=[B/k for k in 'plan.md run.ps1 pool20.py bench20.py live20.py options20.py policy20.py test20.py sample20.py solve20.py train20.py game20.json ppo20.pt play20.py human20.py human_test20.py'.split()]
    files+=sorted((B/'train').glob('*.csv'))+sorted((B/'check').glob('*.csv'))
    files+=[REF/'results/games.csv',REF/'results/frozen.txt',REF/'results/ranking.csv',REF/'human19.py',REF/'kyoh40.py']
    files+=[p for p in sorted((REF/'human/20261227-020615').glob('*')) if p.is_file()]
    with (R/'frozen.txt').open('x') as f:
        for file in files:f.write(digest(file)+'  '+file.relative_to(B.parent).as_posix()+'\n')
def check():
    verify()
    lines=(R/'frozen.txt').read_text().splitlines()
    for line in lines:
        sha,path=line.split('  ',1)
        assert digest(B.parent/path)==sha,path
    print('frozen',len(lines),digest(R/'frozen.txt'))
if __name__=='__main__':
    if '--write' in sys.argv:write()
    check()
