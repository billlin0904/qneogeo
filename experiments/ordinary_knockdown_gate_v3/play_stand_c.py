"""P2 Iori variant for the Guard AB runtime. No access to P1 inputs."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import play40_ab as ab


class StandCWake(ab.core.OrdinaryWake):
    REACH = 100
    NEAR = frozenset((98, 99))
    MOBILE = ab.core.GROUND | {29, 30, 31, 35, 36, 37}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.last_kyo = None
        self.watch_until = self.chain_until = self.recheck = -1
        self.last_punch = -1000

    def trial_pad(self, t, p, q):
        # Only already-rendered animations. Detect the transition just once,
        # even when hitstop holds an ACT for many frames.
        prev, self.last_kyo = self.last_kyo, q.animation
        if (p.character, q.character) == (27, 0):
            gap = abs(p.x - q.x)
            if q.animation in self.NEAR and gap <= self.REACH:
                self.last_punch = t
                self.chain_until = t + 4
            elif t <= self.chain_until and (156 <= q.animation <= 163
                    or 168 <= q.animation <= 174 or q.animation in (129, 130, 131, 235)):
                self.chain_until = t + 4
            if gap <= self.REACH and t >= self.recheck:
                # A close jump C can whiff just beyond the old landing guard.
                landing = prev in (101, 103, 122) and q.animation == 10
                rise = prev in (21, 23) and q.animation in (0, 22)
                # After seeing a heavy punch, start braking a little earlier
                # on the next crouch. Do not lock guard on a held crouch.
                early = (q.animation == 21 and prev != 21 and
                         t - self.last_punch <= 240)
                if landing or rise or early:
                    self.watch_until = t + (12 if landing or early else 6)
                    self.recheck = t + 20
        return super().trial_pad(t, p, q)

    def pad(self, frame, p, q, shield):
        # This layer runs only after the wake-up solver and landing guards.
        # Never clear a confirmed throw, follow-up, stun punish or jump-in.
        available = (not shield and (p.character, q.character) == (27, 0)
                     and 0 < min(p.hp, q.hp) and p.animation in self.MOBILE
                     and abs(p.y - q.y) <= 3 and abs(p.x - q.x) <= self.REACH
                     and self.pressure is None and self.trial is None
                     and self.dizzy is None and self.active_v3 is None
                     and self.pending_v3 is None and self.grabbed is None
                     and (self.started is None or self.option == "dash_throw")
                     and (self.throw_buffer is None or self.throw_buffer.commit is None))
        react = frame <= self.chain_until
        brake = frame <= self.watch_until and q.animation in (0, 1, 2, 10, 21, 22, 23)
        if not available or not (react or brake):
            return super().pad(frame, p, q, shield)

        if self.option == "dash_throw":
            self.started = self.option = self.throw_buffer = None
            self.dashing = False
        self.run_start = self.balanced_start = self.followed_kyo = self.starter = None
        self.aerial_confirm = False
        self.runtime.note = "stand_c_guard" if react else "stand_c_brake"
        return ab.core.fbneo_rollouts.guard(p, q)


class StandCRuntime(ab.RollRuntime):
    def player(self, session):
        player = super().player(session)
        player.__globals__["LiveWake"] = partial(StandCWake, session=session, runtime=self)
        path = session.dir / "policy.json"
        policy = json.loads(path.read_bytes())
        policy["stand_c_guard"] = dict(reach=StandCWake.REACH,
                                      sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        path.write_text(json.dumps(policy, indent=2), encoding="utf8")
        return player
