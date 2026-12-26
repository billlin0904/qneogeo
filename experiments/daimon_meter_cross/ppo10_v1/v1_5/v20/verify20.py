"""Final consistency and link check. No games or model changes."""
from freeze20 import *
from humanstats20 import read,nsum
import re,json,gzip,csv
check()
m=json.loads((R/'overall.json').read_bytes())
n=json.loads((R/'human_stats.json').read_bytes())
games=read(R/'games.csv')
rank=read(R/'ranking.csv')
assert len(games)==5100 and len(rank)==51 and len(read(R/'by_opening.csv'))==50
assert len(read(R/'human_points.csv'))==242 and n['late']['old_loss6']==300
assert n['late']['new_loss6']==166 and n['late']['saved']==22
assert len(read(R/'decisions.csv'))==len(read(R/'picks.csv'))==m['picks']
assert len(read(R/'observations.csv'))==m['obs']
assert len(read(R/'first_points.csv'))==m['different']
assert len(read(R/'execution.csv'))==sum(z['n'] for z in m['sends'].values())
for k in ('v19','v20','gained','lost','grab','miss','old_grab','old_miss','obs','picks','delta'):
    assert nsum(rank,k)==m[k],k
assert all(len(list((B/'runs').glob('*.'+k)))==5100 for k in ('csv.gz','json'))
assert len(list((B/'runs').glob('*.state')))==5100-m['v20']
assert m['delta']==m['gained']-m['lost']==m['v20']-m['v19']
assert (R/'comparison.png').read_bytes().startswith(b'\x89PNG')
for md in ('summary.md','README.md'):
    text=(B/md).read_text(encoding='utf8')
    for p in re.findall(r'\]\(([^)]+)\)',text):assert (B/p).is_file(),p
    assert '\ufffd' not in text
with (R/'artifacts.sha256').open('w') as f:
    for p in sorted([*B.glob('*.md'),*B.glob('*.py'),*B.glob('*.ps1'),*B.glob('*.json'),B/'ppo20.pt',*R.glob('*.csv'),*R.glob('*.json'),*R.glob('*.png'),R/'frozen.txt',*list((B/'human').glob('*'))]):
        if p.is_file():f.write(digest(p)+'  '+p.relative_to(B).as_posix()+'\n')
print('PASS: 5,100 pairs, 51 forms, 50 opening clusters, 242 forks, row totals, hashes, Markdown links')
