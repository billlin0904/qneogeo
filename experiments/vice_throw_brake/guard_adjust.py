"""Vice-specific visible jump guard and a short walk-away before unsafe probes."""
from collections import deque
from rules import ViceDefense, NEUTRAL, free


class GuardAdjust(ViceDefense):
    def __init__(self):
        super().__init__()
        self.positions = deque(maxlen=5)

    def _choose(self, before, now, pad, branch, probe):
        v, i = now
        self.positions.append(v.x)
        if (v.character, i.character) == (29, 27):
            side = 1 if i.x > v.x else -1
            back = 128 if side == 1 else 64
            gap = abs(i.x-v.x)
            ground_guard = i.animation in (0,1,2,21,22,23,35,36,37,72) or i.routine == 0x01B2C4
            if (ground_guard and v.y < i.y and v.animation == 123 and gap <= 100 and branch in NEUTRAL
                    and pad in (32, 32|64, 32|128, 64, 128, 0)):
                pad = back
            if (pad == 288 and branch == "neutral_offense" and free(i) and free(v)
                    and gap <= 45 and len(self.positions) == 5 and
                    (v.x-self.positions[0])*side > 0):
                pad = back
            ready = free(i) or (i.animation == 22 and i.routine == 0x014546 and i.hitstop <= 0)
            if (before[0].animation != 158 and v.animation == 158 and v.y == i.y
                    and 53 < gap <= 58 and ready and branch in NEUTRAL and pad & ~224 == 0
                    and not (i.animation == 21 and self.frames_since_low_b < 4)):
                self.up_left = 6
        return super()._choose(before,now,pad,branch,probe)
