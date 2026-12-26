"""Visible FBNeo P1 Daimon 2.1 vs P2 Chizuru. Re-execute the first 10 paired P1 openings."""
from pathlib import Path
B21=Path(__file__).resolve().parents[1]
v17=B21.parent/'v17'
from freeze21 import check
check()
src=(v17/'clark10.py').read_text(encoding='utf-8')
pairs=[
 ('from omega_live import Live','from live_far import Live, fields as fx_telemetry\nassert Live.__module__=="live_far"'),
 ('== Path(__file__).parent','== v17'),
 ('Path(__file__).resolve().parent.parent/f\'pool/',"B21.parent/f'pool/"),
 ('t.set_num_threads(2)','t.set_num_threads(1)'),
 ("record=lookup()['specific']['11-0']","record=lookup()['specific'].get('15-0')"),
 ("dest=neutral_root/datetime.datetime.now().strftime('clark-probe-","dest=B21/'show'/datetime.datetime.now().strftime('far21-"),
 ('range(100,110)','range(150,160)'),
 ('duel_setup(c,r,0,lag,11,0)','duel_setup(c,r,0,lag,15,0)'),
 ("'大門  /  克拉克專屬 11-0'","'大門 v2.1  /  遠切接震'"),
 ('DAIMON AI   +   LEVEL 8 CLARK','DAIMON AI v2.1   +   LEVEL 8 CHIZURU'),
 ('LV 8 克拉克','LV 8 神樂千鶴'),
 ("'克拉克勝'","'神樂勝'"),
 ("dict(clark_D4=","dict(fx_cover='遠距防守',fx_roll='遠距前 AB',fx_farD='遠站 D',fx_stump='遠距切株返',fx_gripped='切株返命中',fx_sync='等待起身',fx_quake='起身地雷震',chi_stump='防後切株返',chi_tenchi='防後天地返',v20_6AB='前 AB 閃身',v20_214D='重超受身',v20_cover='多段續守',v20_punish='閃身接天地返',v20_evade='迴避中',v20_brake='取消抓投',v20_continue='防後續守',cross19='逆向站防',guard18_high='中段站防',guard18_low='下段蹲防',chizuru_block='神樂專屬防禦',block_2a='防後下 A',low_guard='蹲防',stand_guard='站防',clark_D4="),
 ("'Daimon-vs-Clark-L8.mp4'","'Daimon-far21-vs-Chizuru-L8-10.mp4'"),
 ('clark_hp','chizuru_hp'),('clark_act','chizuru_act'),('clark=hp[0]','chizuru=hp[0]'),
 ("game=Neutral();cpu=11","game=Neutral();game.pending=None;game.samples=None;cpu=15"),
 ("==(2,11,129)","==(2,15,129) and r[0x84d7]==0"),
 ("seed=9823+games","seed=169999+games"),
 ("'far14:11-0'","'far14:15-0'"),
 ("print('START',games,flush=True)","print('START',games,pg.mixer.get_init(),flush=True)"),
 ('早 D {bot.events.count("clark_jd_D4")}    下 A {bot.events.count("clark_probe_2a")}    版邊頭上 {bot.events.count("clark_wall_head")}','遠切 {bot.events.count("farx:grip")}    震中 {bot.events.count("farx:quake_hit")}    貝氏觀測 {bot.fx.count}'),
 ('far_observations far_lambda','far_observations far_lambda daimon_x chizuru_x daimon_stop daimon_contact cpu_form fx_count fx_act fx_n fx_lambda fx_q_low fx_q_pressure fx_q_jump fx_q_wait fx_p_cover fx_p_roll fx_p_farD fx_p_stump'),
 ('game.bands[2].lam])','game.bands[2].lam,env.d.x,env.p.x,r[0x8225],r[0x81e2]&96,r[0x84d7],*fx_telemetry(bot)])'),
 ('                native(c)\n                init()',"""                native(c)
                ref=json.loads((B21/'runs'/f'{30+102*(games-1):04d}.json').read_bytes())
                assert hashlib.sha256(bytes(r)).hexdigest()==ref['sha']
                init()"""),
 ('if done:\n                        log.flush()',"""if done:
                        for _ in range(60):
                            pg.event.pump()
                            cam.sound.clear();c.step(0,0);F+=1
                            samples+=len(cam.sound)//4
                            wav.writeframesraw(cam.sound);buf.extend(cam.sound)
                            if len(buf)>=9600 and channel.get_queue() is None:
                                sound=pg.mixer.Sound(buffer=bytes(buf));buf.clear()
                                if channel.get_busy():channel.queue(sound)
                                else:channel.play(sound)
                            draw();vid.stdin.write(pg.image.tobytes(screen,'RGB'))
                            clock+=len(cam.sound)/(4*cam.rate) if cam.sound else 1/60
                            time.sleep(max(0,clock-time.perf_counter()))
                        log.flush()"""),
]
for old,new in pairs:
    assert src.count(old)==1,old
    src=src.replace(old,new)
assert '11-0' not in src and '克拉克' not in src
start=src.index("            label('起身博弈")
stop=src.index("                nb=game.bands",start)
ori=src[start:stop]
src=src[:start]+"""            if bot and bot.fx.display:
                zx=bot.fx.bands[bot.fx.act]
                label(f'遠距確反   /   ACT {bot.fx.act}',478,True)
                label(f'納許＋貝氏  λ {zx.lam:.1%}   N {zx.total}',522)
                label(f'切株返接震   {zx.pi[3]:.1%}',566)
                label(f'後續進攻  {zx.q[1]:.0%}   低段  {zx.q[0]:.0%}',606)
                label(f'起跳  {zx.q[2]:.0%}   等待  {zx.q[3]:.0%}',646)
            else:
"""+''.join('    '+line for line in ori.splitlines(keepends=True))+"            if bot:\n"+src[stop:]
# KO stops the loop before the next pad call can log the impact.
old='                    hud.push(f,hp)'
assert src.count(old)==1
src=src.replace(old,"""                    if hp[0]==0 and bot.chain_fx is not None:
                        route=bot.chain_fx
                        if route.charge is not None and env.d.animation==128:
                            bot.events.append('farx:quake_hit');events.append('farx:quake_hit')
                        elif route.grip and not route.damaged and env.d.animation==142:
                            bot.events.append('farx:landed');events.append('farx:landed')
                    hud.push(f,hp)""")
import sys
program=compile(src,str(v17/'clark10.py'),'exec')
if '--validate' in sys.argv:
    assert 'from live_far import Live, fields' in src and 'Daimon-far21-vs-Chizuru-L8-10.mp4' in src
    assert '*fx_telemetry(bot)' in src and 'fx_p_stump' in src
    exec(compile(src[:src.index('@t.inference_mode()')],'<imports>','exec'))
    assert callable(fx_telemetry)
    print('READY')
else:
    exec(program)
