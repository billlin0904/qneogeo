"""Full AB, buffered close C, then hit-confirmed 6A or direct heavy Aoi Hana."""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import play_full_ab as full
from iori_confirmed_rekka import CloseCRekka
from spacing import SpacedRekka


class RollC:
    # In FBNeo the first ACT 51 is offset 0. C at +29 is accepted at +33.
    # Sending forward with C after crossing can select a throw instead.
    BUFFER = 29
    REACH = 60

    def __init__(self, runtime, original):
        self.runtime = runtime
        self.original = original()
        self.frame = 0
        self.request = self.roll = self.press = self.route = self.before = None

    def confirm(self, p, q, owner):
        t = self.frame
        prev, target = self.before
        route = self.route
        route.observe(t - 1, self.press, "standC", self.before, (p, q), owner.ram())
        blocked = q.routine in full.ab.core.BLOCK and q.contact_flags & 0x60 == 0x20
        if p.hp < prev.hp or blocked or route.aborted or len(route.hits) == len(route.animations):
            self.route = None
            return None
        self.before = (p, q)
        if not route.hits:
            # Release C immediately. Never chain from guard, whiff or an unrelated hit.
            if t - self.press > 14 or q.hp < target.hp or p.animation not in (53, 98, 99):
                self.route = None
                return None
            return 0
        key = route.pad(t, p, q, False)
        if key is None:
            # The final 214C has finished its inputs before ACT 150 connects.
            # Keep observing that last strike without sending another punch.
            if (not route.aborted and len(route.hits) == len(route.animations) - 1
                    and t - route.hits[0][0] <= route.rekka_edges[-1] + 35):
                return 0
            self.route = None
        else:
            self.runtime.note = "ab_c_6a" if key in (65, 129) else "ab_c_rekka"
        return key

    def pad(self, p, q, stock, selected):
        self.frame += 1
        t = self.frame
        pad = self.original.pad(p, q, stock, selected)
        owner = self.runtime.ordinary_owner
        if owner is None or (p.character, q.character) != (27, 0) or min(p.hp, q.hp) <= 0:
            self.request = self.roll = self.route = None
            return pad
        if self.route is not None:
            key = self.confirm(p, q, owner)
            if key is not None:
                return key
        if pad & full.ab.AB == full.ab.AB:
            self.request, self.roll = t, None
            return pad
        if self.request is not None:
            if t - self.request > 5:
                self.request = None
            elif p.animation == 51:
                self.roll, self.request = t - 1, None
        if self.roll is None:
            return pad
        age = t - self.roll
        if p.animation not in (51, 52, 53) or age > self.BUFFER:
            self.roll = None
            return pad
        if age < self.BUFFER:
            return pad
        self.roll = None
        gap = abs(p.x - q.x)
        if (p.animation != 53 or gap > self.REACH or abs(p.y - q.y) > 3
                or max(p.hitstop, q.hitstop) > 0 or q.animation in full.ab.core.FALL):
            return pad
        self.press, self.before = t, (p, q)
        # 京的前 B 收招（ACT 236）可接到距離 60。其餘狀態沿用
        # SpacedRekka 的近 C 命中距離判斷，超過 47 就省略前 A。
        # 兩條路線都等近 C 確實命中，再依換邊後的相對位置送鍵。
        self.route = CloseCRekka() if q.animation == 236 else SpacedRekka()
        self.runtime.note = "ab_close_c"
        owner.session.log("ab_close_c", frame=t, gap=gap, opponent_act=q.animation)
        return 2


class RollCRuntime(full.FullABRuntime):
    def player(self, session):
        player = super().player(session)
        scope = player.__globals__
        scope["LandingRoll"] = partial(RollC, self, scope["LandingRoll"])
        path = session.dir / "policy.json"
        policy = json.loads(path.read_bytes())
        policy["roll_c"] = dict(buffer=RollC.BUFFER, reach=RollC.REACH,
                                followup="6A on Kyo 236, otherwise SpacedRekka",
                                sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        path.write_text(json.dumps(policy, indent=2), encoding="utf8")
        return player
