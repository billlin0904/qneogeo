from play_guard_follow import FollowGuard, blocking


class GroundCover(FollowGuard):
    def __init__(self, ground_frames):
        super().__init__()
        if not 1 <= ground_frames <= 28:
            raise ValueError("ground_frames must be in 1..28")
        self.ground_frames = ground_frames

    def _choose(self, before, now, pad, branch, probe):
        result = super()._choose(before, now, pad, branch, probe)
        vice, iori = now
        # Positive windows all guard the contact frame. Shorten only a freshly
        # armed ground-D timer; every later input uses the original guard path.
        if (vice.character, iori.character) == (29, 27) and vice.animation == 107:
            if self.cover == 28 and blocking(iori) and vice.hitstop > 0:
                self.cover = self.ground_frames
        return result
