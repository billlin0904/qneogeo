"""Continue guarding Vice's landing string after an observed block."""
from guard_adjust import GuardAdjust
from rules import NEUTRAL


def blocking(fighter):
    return fighter.routine in (0x01D130, 0x01D154) and bool(fighter.contact_flags & 0x20)


class FollowGuard(GuardAdjust):
    def __init__(self):
        super().__init__()
        self.cover = 0

    def _choose(self, before, now, pad, branch, probe):
        v, i = now
        if (v.character, i.character) != (29,27):
            self.cover = 0
            return super()._choose(before,now,pad,branch,probe)
        if v.animation in (123,107) and blocking(i) and v.hitstop > 0:
            self.cover = 28
        elif self.cover:
            self.cover -= 1
        if i.animation >= 250 or abs(v.x-i.x)>115:
            self.cover = 0
        if self.cover and branch in NEUTRAL:
            back = 128 if i.x > v.x else 64
            if v.animation == 158:
                # Let the existing grounded anti-throw jump own the next input.
                pad = back
            elif v.animation in (17,18,121,122,123,149,150,151):
                pad = back
            else:
                pad = back | 32
        return super()._choose(before,now,pad,branch,probe)


if __name__ == "__main__":
    import json
    from play_guard_adjust import GuardMatch, play_vice, HERE

    class FollowMatch(GuardMatch):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.mod = FollowGuard()
            play_vice.pg.display.set_caption("KOF98 | P1 Vice vs P2 Iori | Landing follow-up guard")
            path = self.session.dir/"policy.json"
            policy = json.loads(path.read_bytes())
            policy["vice_after_block"] = {"guard_contact_acts":[123,107],"cover_frames":28}
            path.write_text(json.dumps(policy,indent=2),encoding="utf-8")

    play_vice.Match = FollowMatch
    play_vice.ROOT = HERE/"guard_follow_playtest"
    play_vice.main()
