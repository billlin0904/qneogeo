"""Four scoped, headless, paired replays. Run via v21/run.ps1."""
import sys, csv, hashlib, random, collections
from pathlib import Path

V = Path(__file__).resolve().parents[4] / "experiments/daimon_meter_cross/ppo10_v1/v1_5/v21"
sys.path[:0] = [str(V/"chi_far"), str(V/"show")]
import engine18 as eng
from counter21 import Live as Near
from live_far import Live as Far

CASES = [(3,2548), (5,1994), (8,2426), (7,1695)]
FOLDERS = {Near:"counter21-20261227-042004", Far:"far21-20261227-044511"}
COLS = "daimon_pad daimon_hp chizuru_hp daimon_act chizuru_act daimon_x chizuru_x daimon_stop daimon_contact".split()


def run(c, r, net, neutral):
    for rnd, F in CASES:
        live = Far if rnd == 8 else Near
        path = V/"show"/FOLDERS[live]
        with (path/"frames.csv").open(encoding="utf-8-sig") as f:
            ref = [row for row in csv.DictReader(f) if int(row["round"]) == rnd]
        assert ref[F-1]["action"] == "v17_jump_d"
        origin = None
        for duration in (0, 2, 4):
            c.load(path/f"{149+rnd}.state")
            eng.native(c)
            env = eng.Arena(c)
            ram = bytearray(65536)

            def sync():
                ram[:] = bytes(r)
                ram[0x8100:0x8500] = ram[0x8300:0x8500]+ram[0x8100:0x8300]
                env.p,env.d = eng.fighters(ram)
                env.r = ram
            sync()
            env.hist = collections.deque([env.frame(0)]*40, maxlen=40)
            env.prev = False
            env.block = env.tries = env.capture = env.damage = env.taken = env.hit = env.chip = env.f = 0
            env.delay, env.enemy = 0, "guard"
            game = eng.Neutral()
            game.pending = game.samples = None
            seed = 169999+rnd
            rng = random.Random(seed)
            bot = live(net, seed, eng.Belief(0))

            def decide():
                return game.choose(neutral, env, rng, bot.events)

            forced = 0
            first = None
            for t in range(1, F+60):
                if t == F:
                    gap = abs(env.d.x-env.p.x)
                    assert gap == (86 if rnd == 7 else 80)
                    state = hashlib.sha256(bytes(r)).digest()
                    if duration == 0:
                        origin = state
                    assert origin == state
                    base = eng.read_life(ram)
                    if gap == 80:
                        forced = duration
                s = eng.face(env.p, env.d)
                game.observe(env,bot.events)
                # Hold guard externally before asking the unmodified policy to choose.
                manual = F <= t < F+forced
                x = eng.orient(64,s) if manual else (bot.pad(env,decide) or 0)
                if t == F+forced:
                    resume = bot.action
                c.step(x,0)
                sync()
                env.hist.append(env.frame(eng.orient(x,s)))
                h,k = eng.read_life(ram)
                if t < F or not forced:
                    z = ref[t-1]
                    check = (x,h,k,env.d.animation,env.p.animation,env.d.x,env.p.x,r[0x8225],r[0x81e2]&96)
                    assert check == tuple(int(z[q]) for q in COLS) and bot.action == z["action"], (rnd,t,check,bot.action,z["action"])
                if t >= F and first is None and (h,k) != tuple(base):
                    first = (t-F, env.d.animation, env.p.animation)
                if t == F+42:
                    damage = (base[0]-h,base[1]-k)
                    start = first
            print("AUDIT", rnd,F,duration,forced,resume,start,damage,(base[0]-h,base[1]-k),flush=True)


if __name__ == "__main__":
    eng.launch(run)
