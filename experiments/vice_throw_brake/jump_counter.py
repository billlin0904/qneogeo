"""Hit-confirmed punish after Iori's own anti-throw jump, P2 Iori vs P1 Vice."""
from iori_confirmed_rekka import CloseCRekka
from fbneo_rollouts import guard


class HeavyRekka(CloseCRekka):
    animations = (98, 142, 146, 150)
    forward_a_edge = None
    hits_before_rekka = 1
    rekka_edges = (8, 33, 61)


class JumpCounter:
    def __init__(self, height=211):
        self.height = height
        self.start = self.press = self.impact = self.close = None
        self.route = HeavyRekka(prior_hits=1)

    def apply(self, t, old, now, pad, began, ram):
        v, i = now
        ov, oi = old
        if began:
            self.start = t
            self.press = self.impact = self.close = None
            self.route = HeavyRekka(prior_hits=1)
        if self.start is None:
            return pad
        if (i.character != 27 or v.character != 29 or i.animation >= 250 or
                min(i.hp, v.hp) <= 0 or max(i.hp, v.hp) > 103 or t-self.start > 155):
            self.start = None
            return pad
        age = t-self.start
        if age < 6:
            return pad
        if self.close is not None:
            # CloseCRekka expects the opponent's combo counter in the P2 slot.
            self.route.observe(t-1,self.close,"standC",(oi,ov),(i,v),{0x84B1:ram[0x82B1]})
            follow = self.route.pad(t,i,v,False)
            if follow is not None:
                return follow
            if self.route.aborted or len(self.route.hits)==4 or (not self.route.hits and t-self.close>18):
                self.start = None
                return pad
            return 2 if t-self.close < 3 else 0
        if self.press is None:
            if v.animation == 158 and t-self.start <= 10:
                return 0
            if v.animation != 159 or i.y >= 216 and t-self.start > 10:
                self.start = None
                return pad
            if i.y < 216 and i.animation not in (4,5,15,16):
                self.start = None
                return pad
            edge = 14 if i.animation in (15,16) else 22
            if age >= edge and i.y < 216 and abs(v.x-i.x) <= 53:
                self.press = t
                return 2
            return 0
        if self.impact is None:
            if (i.animation in (101,122) and v.hp < ov.hp and i.hitstop > 0
                    and i.hp == oi.hp and ram[0x82B1] == 1):
                self.impact = t-1
            elif i.y >= 216 or (v.contact_flags & 32 and v.hitstop > 0):
                self.start = None
                return guard(i,v)
        if self.impact is not None and i.hitstop <= 0 and i.y >= self.height:
            if abs(i.x-v.x) <= 55:
                self.close = t
                return 2
            self.start = None
            return pad
        return 0
