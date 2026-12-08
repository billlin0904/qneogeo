"""Ten human Vice rounds against Iori with a shorter ground-D guard window."""
import json

from ground_cover import GroundCover
from play_guard_adjust import GuardMatch, play_vice, HERE


class GroundCoverMatch(GuardMatch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mod = GroundCover(10)
        play_vice.pg.display.set_caption("KOF98 | P1 Vice vs P2 Iori | Ground D 10 / Jump D 28")
        path = self.session.dir / "policy.json"
        policy = json.loads(path.read_bytes())
        policy["vice_after_block"] = {"ground_d_frames": self.mod.ground_frames, "jump_d_frames": 28}
        path.write_text(json.dumps(policy, indent=2), encoding="utf-8")


if __name__ == "__main__":
    play_vice.Match = GroundCoverMatch
    play_vice.ROOT = HERE / "ground_cover_playtest"
    play_vice.main()
