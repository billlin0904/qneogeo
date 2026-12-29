"""Live execution overlay for the frozen 53-action policy. No look-ahead."""
from strategy import Driver, INDEX, NAMES
from lab import mask, flip, word, hp, bcd, signed
from options import motion

MIRROR = 15
REFLECT = 169
GUARD = (29, 30, 36)
AFTER_CHIP = 25


class ConfirmC:
    """Only cancel a real close C (98), or the crouching C of a guard punish."""
    def __init__(self, m, crouch=False):
        self.name = 'mid_clone' if crouch else 'poke'
        self.right = m.face()
        self.t = 0
        self.mine = hp(m.r, m.me)
        self.last = hp(m.r, m.them)
        self.bar = m.r[m.me + 0x1e2] > 0
        self.first = 106 if crouch else 98
        self.hits = []
        self.cancelled = False
        self.route = '2C' if crouch else '5C'
        self.pad = [mask(self.route)]*6 + [0]*48
        self.pad[11:17] = [mask('6A')]*6
        if self.bar:
            self.pad[30:] = motion('2141236A')
        else:
            self.pad[30:44] = motion('63214D')
            # One tick earlier than the original crouch route. At t=50 a recovered
            # opponent can block the second D after a close standing C.
            self.pad[49:] = [mask('D')]*3

    def stop(self):
        self.cancelled = True
        return None

    def next(self, m):
        t, r = self.t, m.r
        if t >= len(self.pad):
            return None
        a, b = m.me, m.them
        x, y = word(r, a+114), word(r, b+114)
        life = hp(r, b)
        # The first six pads have no horizontal component. A rolling foe
        # can cross us during startup. Orient 6A at the actual hit, then
        # cancel if the target crosses again during the buffered motion.
        if self.mine != hp(r, a) or (t > 11 and self.right != m.face()) or not life:
            return self.stop()
        if life < self.last:
            self.hits.append((x, bcd(r[b+0x1b1])))
        self.last = life
        if t == 11:
            self.right = m.face()
            if (self.hits != [(self.first, 1)] or x != self.first or 26 <= y <= 38
                    or r[b+0x1d7] or abs(signed(r,a+38)-signed(r,b+38)) > 3):
                # The base poke releases C at tick 6 and waits to tick 16.
                # Keep that same recovery on whiff, guard, or far C.
                self.cancelled = True
                self.pad = self.pad[:11] + [0]*5
            else:
                self.route += '_6A'
        # The motion can begin in hitstop. Withhold the actual button
        # if 6A did not score the second hit of the same combo.
        if t == (42 if self.bar else 38):
            if self.hits != [(self.first, 1), (212, 2)] or x != 212 or 26 <= y <= 38:
                return self.stop()
            if self.bar and not r[a+0x1e2]:
                return self.stop()
            self.route += '_seal' if self.bar else '_nor'
        self.t += 1
        return self.pad[t] if self.right else flip(self.pad[t])


class PunishDriver(Driver):
    def __init__(self, m, book):
        super().__init__(m, book)
        self.chip = None
        self.forced = None

    def tick(self, key):
        m = self.m
        r, a, b = m.r, m.me, m.them
        before = hp(r, a)
        done = super().tick(key)
        # ACT 36 may be a prolonged proximity guard. Require actual chip
        # and simultaneous impact freeze before timing a punish.
        if (done or r[b+112] != MIRROR or word(r, b+114) != REFLECT
                or word(r, a+114) not in GUARD or not 30 <= m.gap() <= 52):
            self.chip = None
        elif before - hp(r, a) == 1 and 0 < r[a+0x125] < 128 and 0 < r[b+0x125] < 128:
            self.chip = (self.frames, m.face())
        return done

    def poll(self):
        self.forced = None
        if self.chip and self.frames + 1 - self.chip[0] >= AFTER_CHIP:
            start, right = self.chip
            self.chip = None
            m, r = self.m, self.m.r
            a,b = m.me,m.them
            if (self.frames + 1 - start == AFTER_CHIP and m.face() == right
                    and (not self.current or self.current.name in ('block_low','block_high'))
                    and not self.wake and r[b+112] == MIRROR and word(r,b+114) == REFLECT
                    and word(r,a+114) in GUARD and 30 <= m.gap() <= 52
                    and not any(0 < r[z+0x125] < 128 or r[z+0x1d7] for z in (a,b))
                    and abs(signed(r,a+38)-signed(r,b+38)) <= 3):
                self.current = None
                self.ctx, self.last_game = '', {}
                self.forced = INDEX['poke' if m.gap() <= 46 else 'mid_clone']
                return None
        return super().poll()

    def choose(self, i):
        if self.forced is not None:
            assert i == self.forced
            self.memory.pending = None
            self.name = NAMES[i]
            self.last_choice = self.frames
            self.events.append('punish_169')
            self.current = ConfirmC(self.m, crouch=self.name == 'mid_clone')
            return self.current.next(self.m)
        m = self.m
        if i == INDEX['poke'] and m.r[m.them+112] < 38:
            # A rush can turn an initial gap of 65 into a close C. Check
            # ACT on contact instead of rejecting by the starting distance.
            opt = ConfirmC(m)
            initial = super().choose(i)
            self.current = opt
            key = opt.next(m)
            assert initial == key
            return key
        return super().choose(i)
