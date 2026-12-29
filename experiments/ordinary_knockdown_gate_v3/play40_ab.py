"""Opt-in P2 Iori experiment. Preserve the original 40-round controller and files."""
from functools import partial
from pathlib import Path
import json
import sys

import play20 as core
from play_live_lex import main as play

# In the P2 adapter, the fighter blocks have already been swapped by p2ram.
# The raw FBNeo P2 guard reserve at 0x8446 is consequently at 0x8246 here.
OWN_GUARD = 0x8246
LIMIT = 20
COOLDOWN = 90
AB = core.fbneo_rollouts.A | core.fbneo_rollouts.B

def eligible(p, q, reserve, previous_act, previous_pad, selected):
    forward = 128 if p.x < q.x else 64
    back = forward ^ 192
    return (
        (p.character, q.character) == (27, 0) and min(p.hp, q.hp) > 0
        and 0 <= reserve <= LIMIT and previous_act == 46 and q.animation == 98
        and 32 <= abs(p.x-q.x) <= 55 and abs(p.y-q.y) <= 3
        and p.animation in (29, 30, 31, 35, 36, 37)
        and p.routine not in core.BLOCK | {0x1D1C0}
        and max(p.hitstop, q.hitstop) <= 0
        and previous_pad in (back, back | 32) and selected in (back, back | 32)
    )

class GuardRoll:
    """Only change an already selected guard, before contact. No GC or P1 inputs."""
    def __init__(self, runtime, original):
        self.runtime = runtime
        self.original = original()
        self.previous_act = None
        self.previous_pad = 0
        self.frame = self.ready = 0

    def pad(self, p, q, stock, selected):
        self.frame += 1
        pad = self.original.pad(p, q, stock, selected)
        owner = self.runtime.ordinary_owner
        if (owner is not None and self.frame >= self.ready and pad == selected
                and owner.active_v3 is None and owner.pending_v3 is None
                and owner.dizzy is None and owner.trial is None
                and owner.pressure is None and owner.started is None):
            reserve = owner.ram()[OWN_GUARD]
            if eligible(p, q, reserve, self.previous_act, self.previous_pad, pad):
                pad = (128 if p.x < q.x else 64) | AB
                self.ready = self.frame + COOLDOWN
                self.runtime.note = "low_guard_forward_ab"
                owner.session.log("low_guard_forward_ab", frame=self.frame,
                                  gap=abs(p.x-q.x), reserve=reserve, pad=pad)
        self.previous_act, self.previous_pad = q.animation, pad
        return pad

class RollRuntime(core.TestRuntime):
    def player(self, session):
        factory = super().player(session)
        scope = factory.__globals__
        scope["LandingRoll"] = partial(GuardRoll, self, scope["LandingRoll"])
        path = session.dir / "policy.json"
        config = json.loads(path.read_bytes())
        config["low_guard_forward_ab"] = dict(limit=LIMIT, cooldown=COOLDOWN,
            trigger="Kyo 46 -> 98", gap=[32,55], mode="ordinary roll only")
        path.write_text(json.dumps(config, indent=2), encoding="utf8")
        return factory

def main():
    runtime = RollRuntime()
    runtime.rounds = 40
    runtime.root = Path("D:/OBS Videos/KOF98-AB-Playtest")
    runtime.root.mkdir(parents=True, exist_ok=True)
    title = "KOF98 | P1 Kyo vs P2 Iori | Ordinary v3 + Guard AB | 40 rounds"
    caption = core.pygame.display.set_caption
    core.pygame.display.set_caption = lambda *args: caption(title)
    sys.argv[1:] = ["--v4", "--stage3", "--hud", "--rounds", str(runtime.rounds),
                    "--output-dir", str(runtime.root / "series")]
    try:
        play(global_runtime=runtime)
    finally:
        runtime.close()
        core.pygame.quit()
        if getattr(getattr(runtime,"session",None),"dir",None):
            (runtime.session.dir / "closed.flag").write_text("closed", encoding="ascii")

if __name__ == "__main__":
    main()
