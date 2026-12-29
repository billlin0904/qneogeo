"""Opt-in P2 Iori vs Kyo. Respond to visible attack startup, never P1 inputs."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import play_stand_c as sc

ab = sc.ab
# (frames of standing guard before rolling, max initial distance)
# A simultaneous AB on the very first frame of 6B often leaks a jab.
STARTUP = {236: (8, 96), 98: (0, 62), 99: (4, 88),
           156: (6, 92), 168: (6, 94)}


class FullRoll:
    def __init__(self, runtime, original):
        self.runtime = runtime
        self.original = original()
        self.frame = self.ready = self.cover = 0
        self.last = self.due = None
        self.cancelled = False

    def pad(self, p, q, stock, selected):
        self.frame += 1
        t = self.frame
        pad = self.original.pad(p, q, stock, selected)
        owner = self.runtime.ordinary_owner
        act = q.animation
        fresh = self.last != act
        self.last = act
        if fresh:
            self.due = None
            self.cancelled = False
        if owner is None or (p.character, q.character) != (27, 0) or min(p.hp, q.hp) <= 0:
            return pad
        gap = abs(p.x - q.x)
        forward = 128 if p.x < q.x else 64
        back = forward ^ 192
        if pad & ab.AB == ab.AB:
            # Preserve the existing jump C vs GC-CD, guard cancel and low-guard routes.
            self.due = None
            self.ready = t + 32
            return pad
        if t < self.cover:
            # A successful roll swaps sides. Recompute back on every frame.
            return back
        if (act not in STARTUP or t < self.ready or abs(p.y - q.y) > 3
                or owner.active_v3 is not None or owner.pending_v3 is not None
                or owner.dizzy is not None or owner.trial is not None
                or owner.pressure is not None or owner.grabbed is not None
                or (owner.started is not None and owner.option != "dash_throw")
                or (owner.throw_buffer is not None and owner.throw_buffer.commit is not None)):
            self.due = None
            return pad
        delay, reach = STARTUP[act]
        # stock is Kyo's. Only the swapped Iori block can authorize spending a bar.
        if p.routine in ab.core.BLOCK:
            self.due = None
            if (not self.cancelled and p.contact_flags & 0x60 == 0x20
                    and 1 <= p.hitstop <= 10 and gap <= 82
                    and 1 <= owner.ram()[0x82e2] <= 5 and owner.ram()[ab.OWN_GUARD] <= ab.LIMIT):
                self.cancelled = True
                return self.roll(owner, act, gap, forward, "guard_cancel_ab")
            return pad
        if (p.animation not in sc.StandCWake.MOBILE | {47} or p.routine == 0x1D1C0
                or max(p.hitstop, q.hitstop) > 0 or gap > reach):
            self.due = None
            return pad
        if fresh:
            self.due = t + delay
        if self.due is None:
            return pad
        if owner.option == "dash_throw":
            owner.started = owner.option = owner.throw_buffer = None
            owner.dashing = False
        owner.run_start = owner.balanced_start = owner.followed_kyo = owner.starter = None
        if t < self.due:
            self.runtime.note = "ab_stand_brake"
            return back
        return self.roll(owner, act, gap, forward, "startup_ab")

    def roll(self, owner, act, gap, forward, reason):
        self.due = None
        self.cover = self.frame + 26
        self.ready = self.frame + 32
        self.runtime.note = reason
        owner.session.log(reason, frame=self.frame, gap=gap, opponent_act=act, pad=forward | ab.AB)
        return forward | ab.AB


class FullABRuntime(sc.StandCRuntime):
    def player(self, session):
        player = super().player(session)
        scope = player.__globals__
        scope["LandingRoll"] = partial(FullRoll, self, scope["LandingRoll"])
        path = session.dir / "policy.json"
        policy = json.loads(path.read_bytes())
        policy["ab_evade"] = True
        policy["full_ab"] = dict(startup=STARTUP, sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        path.write_text(json.dumps(policy, indent=2), encoding="utf8")
        return player
