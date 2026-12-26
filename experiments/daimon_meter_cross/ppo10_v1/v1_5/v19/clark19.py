"""Replayable ten-game Level 8 Clark series using the frozen v1.9 policy."""
from pathlib import Path
import hashlib
base19=Path(__file__).resolve().parent
v17=base19.parent/'v17'
for line19 in (base19/'results'/'frozen.txt').read_text(encoding='utf-8-sig').splitlines():
    sha19,rel19=line19.split('  ',1)
    assert hashlib.sha256((base19/rel19).read_bytes()).hexdigest()==sha19.lower(),rel19
source19=(v17/'clark10.py').read_text(encoding='utf-8')
for a19,b19 in [
    ('from omega_live import Live','from live19 import Live\nfrom policy19 import load19\nassert Live.__module__=="live19"\nload19()'),
    ('== Path(__file__).parent','== v17'),
    ("dest=neutral_root/datetime.datetime.now().strftime('clark-probe-","dest=base19/datetime.datetime.now().strftime('clark19-"),
    ("'大門  /  克拉克專屬 11-0'","'大門 v1.9  /  克拉克專屬'"),
    ('DAIMON AI   +','DAIMON AI v1.9   +'),
    ("dict(clark_D4=","dict(cross19='逆向站防',guard18_high='中段站防',guard18_low='下段蹲防',clark_D4="),
    ("'Daimon-vs-Clark-L8.mp4'","'Daimon-v1.9-vs-Clark-L8-10.mp4'"),
    ("print(dest,flush=True)","print('v1.9',dest,flush=True)"),
    ("game=Neutral();cpu=11","game=Neutral();game.pending=None;game.samples=None;cpu=11"),
    ("print('START',games,flush=True)","print('START',games,pg.mixer.get_init(),flush=True)"),
    ("if done:\n                        log.flush()","if done:\n                        pg.event.pump();pg.time.wait(800)\n                        log.flush()")
]:
    assert source19.count(a19)==1,a19
    source19=source19.replace(a19,b19)
exec(compile(source19,str(v17/'clark10.py'),'exec'))
