"""Local Chizuru recovery punish trial; otherwise dispatch to the frozen v2.1."""
from collections import deque
from live21 import Live as V21, face, orient, release
from moves import command

class GuardHistory:
    def __init__(self):
        self.frames = deque(maxlen=28)

    def observe(self, d, p, gap, stop, flag):
        # Frame just completed. Only positive guard contact can arm a punish.
        guard = 26 <= d <= 38 and flag == 32
        q = self.frames
        q.append((p, flag, stop, guard and 0 < stop < 100))
        if not guard or gap > 70:
            return
        if p == 181 and len(q) > 1 and q[-2][0] == 179:
            if any(act == 179 and block for act, _, _, block in q):
                return 'stump'
        if p == 169 and len(q) >= 22 and q[-21][3]:
            prev, contact, freeze, _ = q[-22]
            if (prev != 169 or contact != 32 or freeze >= 100) and all(q[-j][0] == 169 for j in range(1,22)):
                return 'tenchi'

class Live(V21):
    def install20(self, seed):
        super().install20(seed)
        self.chi_guard = GuardHistory()
        self.chi_keys = deque()

    def pad(self, e, decide):
        if e.d.character != 2 or e.p.character != 15 or e.r[0x82d7] != 0:
            self.chi_guard.frames.clear()
            self.chi_keys.clear()
            return super().pad(e, decide)
        _, d, p, gap, _, h, k = e.hist[-1]
        move = self.chi_guard.observe(d,p,gap,e.r[0x8425],e.r[0x83e2]&96)
        # A special can deal chip damage in blockstun. Keep the contact clock.
        guarded = 26 <= d <= 38 and (e.r[0x83e2]&96)==32
        if min(h,k) <= 0 or (h < e.hist[-2][-2] and not guarded):
            self.chi_keys.clear()
            self.chi_guard.frames.clear()
        elif move and not self.chi_keys and not (self.r20 and self.r20.sent):
            s = face(e.p,e.d)
            release(self)
            self.r20 = None
            self.reply.shield = 0
            self.chi_move = move
            self.chi_keys.extend(command(move,'C',s,hold=2,press=4 if move=='stump' else 3))
            self.chi_keys.extend([orient(96,s)]*5)
            self.events.append('chi21:'+move)
        if self.chi_keys:
            self.learn20(p,15,0)
            self.no_grab20 = max(0,self.no_grab20-1)
            self.action = 'chi_'+self.chi_move
            return self.chi_keys.popleft()
        return super().pad(e,decide)
