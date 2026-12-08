"""Post-process only the Vice matchup's walk-in probe and grounded throw cue."""
from dataclasses import dataclass

GROUND = 216
FREE = {0x013AC8, 0x014258, 0x0142EC, 0x014394, 0x014446}
NEUTRAL = {"neutral_offense", "post_block", "defense"}


def free(actor):
    return (actor.y == GROUND and actor.hitstop <= 0 and actor.routine in FREE
            and actor.animation in (0, 1, 2, 21, 22, 23))


@dataclass
class ViceDefense:
    jump: bool = True
    brake: bool = True
    brake_distance: int = 55
    up_left: int = 0
    braking: bool = False
    frames_since_low_b: int = 99

    def input(self, before, now, pad, branch, probe=True):
        sent, action = self._choose(before, now, pad, branch, probe)
        self.frames_since_low_b = 0 if sent & 288 == 288 else self.frames_since_low_b + 1
        return sent, action

    def _choose(self, before, now, pad, branch, probe):
        old_v, old_i = before
        v, i = now
        if (v.character, i.character) != (29, 27):
            self.up_left, self.braking = 0, False
            return pad, ""
        delta = v.x - i.x
        gap = abs(delta)
        toward = 128 if delta > 0 else 64
        sign = 1 if delta > 0 else -1
        cue = old_v.animation != 158 and v.animation == 158
        # The crouch transition can still show ACT 21 after a 2B has been buffered.
        pending_low_b = i.animation == 21 and self.frames_since_low_b < 4
        if (self.jump and cue and gap <= 53 and v.y == GROUND and free(i) and not pending_low_b
                and branch in NEUTRAL and pad & ~224 == 0):
            self.up_left = 6
        if self.up_left:
            if v.animation == 166 or i.animation >= 250 or i.hitstop > 0:
                self.up_left = 0
            else:
                self.up_left -= 1
                self.braking = False
                return 16, "jump"
        # Latch while Vice is still walking in after Iori has stopped.
        closing = ((old_v.x - old_i.x) * delta > 0 and (v.x - old_v.x) * sign < 0
                   and ((i.x - old_i.x) * sign > 0 or self.braking))
        self.braking = (self.brake and probe and branch == "neutral_offense" and pad == toward
                        and free(i) and free(v) and gap <= self.brake_distance and closing)
        return (0, "brake") if self.braking else (pad, "")
