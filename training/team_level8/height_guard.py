"""Shared AES team guard posture. Read only the current frame, never the CPU pad."""
import json
from functools import lru_cache
from pathlib import Path

TABLE = (Path(__file__).resolve().parents[2] /
         "experiments/daimon_meter_cross/ppo10_v1/v1_5/v18/defense18.json")
TEAM = (27, 2, 15)
LABEL = '中段站防'
GUARD = frozenset(range(26, 39))
READY = GUARD | {0, 1, 2, 21, 22, 23, 45, 46, 47}
# Kyo and Shermie: the early hit can miss over a short crouching hurtbox.
# v18 observed no low hit in the first phase of either move. Do not infer
# this property for other moves (e.g. Rugal 159 has actual low samples).
SKIPPABLE = {(0,236), (22,227)}


def word(r, i):
    return r[i] | (r[i + 1] << 8)


def signed(r, i):
    return (word(r, i) ^ 32768) - 32768


@lru_cache(maxsize=1)
def load_table():
    # v18 paired contacts: stand blocked, crouch hurt, no contradictory labels.
    data = json.loads(TABLE.read_bytes())
    return {tuple(map(int, k.split(','))): v for k, v in data.items()
            if v['active'] and v['level'] == 'mid' and v['mid'] == v['n'] >= 2}


class HeightGuard:
    def __init__(self):
        self.table = load_table()
        self.key = None
        self.stop = 255
        self.age = 0
        self.stage = 1
        self.event = None

    def adjust(self, r, pad, locked=False, me=0x8100, foe=0x8300):
        """Call exactly once per tick, even while another system owns the input."""
        self.event = None
        us, them = word(r, me+114), word(r, foe+114)
        key = (r[foe+112], r[foe+0x1d7], them)
        stop = r[me+0x125]
        edge = 0 < stop < 128 and (self.stop >= 128 or self.stop < stop)
        self.stop = stop
        if self.key != key:
            self.key, self.age, self.stage = key, 0, 1
        else:
            self.age += 1
            if edge and (r[me+0xe2] & 96) == 32 and us in GUARD:
                self.stage += 1

        if (locked or pad not in (96, 160) or r[me+112] not in TEAM or us not in READY
                or max(r[me+312], r[foe+312]) >= 128 or r[me+0xe2] & 64):
            return pad
        entry = self.table.get((*key, self.stage))
        skipped = False
        if entry is None and self.stage == 1 and (key[0],them) in SKIPPABLE:
            entry = self.table.get((*key, 2))
            skipped = True
        if not entry:
            return pad
        # Measure age from the first observed ACT. The next input is applied at age+1.
        # A new ACT (including landing or a low follow-up) cancels the window.
        dx = signed(r, foe+24) - signed(r, me+24)
        # During aerial overlap preserve the native cross-up controller's
        # full input. Standing into the incoming sprite can turn a ducked
        # jump-in into a hit before the facing has switched.
        if abs(dx) <= 7 and signed(r,me+38)-signed(r,foe+38) > 6:
            return pad
        # Missing the first impact also removes the 10-11 ticks of hitstop.
        early,late = entry['first']-9,entry['last']+2
        if skipped:
            # Allow the earlier, crouch-safe opener to finish first (12/16).
            early=max(early-11,13 if key[0]==0 else 17)
            late-=10
        if not early <= self.age+1 <= late:
            return pad
        # maxGap was measured at the start of a stage. Pushback after a
        # confirmed block can take us beyond that range before the next kick.
        if self.stage == 1 and abs(dx) > entry['maxGap']+12:
            return pad
        # Keep the upstream cross-up direction. Do not reinterpret a forward
        # diagonal in a command as down-back just because an overhead exists.
        if us not in GUARD and (not dx or pad != (96 if dx > 0 else 160)):
            return pad
        new = pad & ~32
        self.event = dict(who=r[me+112], foe=key[0], ex=key[1], act=them,
                          stage=self.stage, late_window=skipped, age=self.age, gap=abs(dx), own_act=us,
                          raw=pad, pad=new)
        return new

    def log(self, stream, n, frame):
        if self.event:
            print(json.dumps(dict(round=n, f=frame, **self.event)), file=stream)
