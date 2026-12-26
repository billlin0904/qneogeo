"""Daimon P2 followups, using only current and past visible fighter state."""
from roll import command, face, orient


class String:
    def __init__(self, name, sign):
        self.name = name
        self.sign = sign
        self.age = 0
        self.keys = []
        self.label = name
        self.connected = False

    def send(self, label, keys):
        self.label = label
        self.keys = list(keys)

    def step(self, e):
        _, d, p, gap, dy, own, hp = e.hist[-1]
        prev = e.hist[-2]
        if (not 0 < min(own, hp) or max(own, hp) > 103 or own < prev[-2]
                or d >= 250 or 70 <= d < 80 or e.d.character != 2):
            return None
        self.age += 1
        t, s = self.age, self.sign
        hit = hp < prev[-1]
        if self.name == 'storm':
            if t == 1:
                if not 1 <= e.r[0x84e2] <= 5:
                    return None
                self.storm_max = bool(e.r[0x84bb])
                keys = command('storm','B',s)
                if self.storm_max:
                    keys = [k | 512 if k & 256 else k for k in keys]
                self.send('storm',keys)
            if t == 24 and d not in (197,169,199,178):
                return None
            # Follow the two direction reversals during the throw animation.
            # Count visible action frames so longer super freezes do not
            # consume the follow-up window. Use the initial facing as reference.
            self.phase_age = getattr(self, 'phase_age', 0) + 1 if d == prev[1] else 1
            if d in (170,179) and self.phase_age == 44 and p >= 400 and self.label == 'storm':
                self.send('storm2',command('storm2','B',-s,phase='storm'))
            if d in (173,182) and self.phase_age == 29 and p >= 400 and self.label == 'storm2':
                last = 'storm3max' if d == 182 else 'storm3'
                phase = 'storm2_max' if d == 182 else 'storm2_normal'
                self.send(last,command(last,'B',s,phase=phase))
            if t > 540 or (t > 75 and d not in range(169,190) and not (d in (197,199) and t < 127)):
                return None
        elif self.name == 'jump_stump':
            # Release a held back direction before 9, otherwise the hop can become vertical.
            if t <= 2:
                return 0
            t -= 2
            if t <= 2:
                return orient(144,s)
            if 19 <= t <= 22:
                return 512
            if hit and d == 123:
                self.connected = True
            if t == 43 and not self.connected:
                return None
            if 43 <= t <= 46:
                return 2
            if t > 46:
                return None  # Existing close-C confirm owns the next hit.
        elif self.name == 'mid_head':
            if hit and d == 209 and dy < 0 and gap <= 70:
                # A low counter launch allows a roll. Normal launch needs immediate 41236A.
                self.name = 'roll_cloud' if 120 <= p <= 123 and -35 <= dy < 0 else 'direct_cloud'
                self.age = 1
                if self.name == 'roll_cloud':
                    self.send('roll_cloud', command('ukemi','B',s))
                else:
                    self.send('direct_cloud',command('cloud','A',s,hold=1))
            elif t <= 5:
                return orient(162,s)
            elif t > 17:
                return None
        elif self.name in ('roll_cloud','direct_cloud'):
            if self.name == 'roll_cloud' and t == 40:
                if p != 288 or gap > 75:
                    return None
                self.send('roll_catch',command('cloud','A',s,hold=1))
            if hit and d == 139:
                self.age = 1
                self.name = self.label = 'cloud_land'
            elif t > (83 if self.name == 'roll_cloud' else 49) or d == 138:
                return None
        elif self.name == 'cloud_land':
            if t == 60:
                if p not in (313, 326) or d not in (0,1,2):
                    return None
                self.send('cloud_quake',command('quake','A',face(e.p,e.d)))
            if hit or t > 96:
                return None
        else:
            jab = not self.name.startswith('close_')
            if t <= 4:
                return 33 if jab else 2
            if jab and e.p.character==11:
                from clark_confirm import jab_hit
                self.connected = self.connected or jab_hit(e)
            elif hit and d == (80 if jab else 98) and abs(dy)<=2:
                self.connected = True
            if t == 12:
                if not self.connected:
                    return None
                return orient(162,s)
            if t == 13:
                fin = 'hell' if self.name.endswith('_hell') and 1 <= e.r[0x84e2] <= 5 else 'tenchi'
                self.send(self.name,command(fin,'C',s))
            if t > 13 and not self.keys:
                return None  # The standard Tenchi lock handles its wake-up quake.
        return self.keys.pop(0) if self.keys else 0





