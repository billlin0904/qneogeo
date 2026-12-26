"""Same visible ten-game harness, P1 Daimon vs P2 Omega Rugal (36, extra 1)."""
from pathlib import Path
adapter=Path(__file__).with_name('clark19.py').read_text(encoding='utf-8')
exec(adapter[:adapter.index('exec(compile(source19')])
for before,after in [
    ("['specific']['11-0']","['specific']['36-1']"),
    ("'clark19-%Y","'omega19-%Y"),
    ("duel_setup(c,r,0,lag,11,0)","duel_setup(c,r,0,lag,36,1)"),
    ("==(2,11,129)","==(2,36,129) and r[0x84d7]==1"),
    ("cpu=11;f=0","cpu=36;f=0"),
    ('Belief(0)','Belief(36)'),
    ("'far14:11-0'","'far14:36-1'"),
    ("LEVEL 8 CLARK","LEVEL 8 OMEGA RUGAL"),
    ("LV 8 克拉克","LV 8 Ω 路卡爾"),
    ("克拉克專屬","Ω 路卡爾專屬"),
    ("'克拉克勝'","'Ω 路卡爾勝'"),
    ('Daimon-v1.9-vs-Clark-L8-10.mp4','Daimon-v1.9-vs-Omega-Rugal-L8-10.mp4'),
    ('clark_hp','omega_hp'),('clark_act','omega_act'),('clark=hp[0]','omega=hp[0]'),
    ('早 D {bot.events.count("clark_jd_D4")}    下 A {bot.events.count("clark_probe_2a")}    版邊頭上 {bot.events.count("clark_wall_head")}',
     '中段站防 {sum(a.startswith("guard18:") and ":mid:" in a for a in bot.events)}    逆向換防 {sum(a.startswith("cross19:") for a in bot.events)}'),
    ('far_observations far_lambda','far_observations far_lambda daimon_stop daimon_contact omega_ex'),
    ('game.bands[2].lam])','game.bands[2].lam,r[0x8225],r[0x81e2]&96,r[0x84d7]])')
]:
    assert source19.count(before)==1,before
    source19=source19.replace(before,after)
assert '克拉克' not in source19 and '11-0' not in source19
exec(compile(source19,str(v17/'clark10.py'),'exec'))
