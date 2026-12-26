"""Use the existing single-play HUD, game audio and continuous capture."""
from pathlib import Path
B20=Path(__file__).resolve().parent
v17=B20.parent/'v17'
source=(v17/'arcade.py').read_text(encoding='utf8')
for a,b in [('from omega_live import Live','from live20 import Live'),
            ('== Path(__file__).parent','== v17'),
            ('dest=neutral_root/','dest=B20/'),
            ('大門  /  防投＋頭目防反','大門  /  v2.0 閃身防反'),
            ("dict(storm=","dict(v20_6AB='前 AB 閃身',v20_214D='重超受身',v20_cover='多段續守',v20_punish='閃身接天地返',v20_evade='迴避中',v20_brake='取消抓投',v20_continue='防後續守',cross19='逆向站防',guard18_high='中段站防',guard18_low='下段蹲防',storm=")]:
    assert source.count(a)==1,a
    source=source.replace(a,b)
exec(compile(source,str(v17/'arcade.py'),'exec'))
