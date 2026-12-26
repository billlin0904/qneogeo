"""Use the existing single-play HUD, game audio and continuous capture."""
from pathlib import Path
B19=Path(__file__).resolve().parent
v17=B19.parent/'v17'
source=(v17/'arcade.py').read_text(encoding='utf8')
for a,b in [('from omega_live import Live','from live19 import Live'),
            ('== Path(__file__).parent','== v17'),
            ('dest=neutral_root/','dest=B19/'),
            ('大門  /  防投＋頭目防反','大門  /  v1.9 逆向防守'),
            ("dict(storm=","dict(cross19='逆向站防',guard18_high='中段站防',guard18_low='下段蹲防',storm=")]:
    assert source.count(a)==1,a
    source=source.replace(a,b)
exec(compile(source,str(v17/'arcade.py'),'exec'))

