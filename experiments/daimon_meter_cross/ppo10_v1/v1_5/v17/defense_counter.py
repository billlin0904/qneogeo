"""Clark counterplay. No CPU pad, future frames or recording IDs."""
from roll import command, face, orient

class Counterplay:
    def __init__(self):
        self.reserve = self.follow = None
        self.keys = []
        self.cool = self.crouch = self.heavy = self.grab = 0
        self.tag = ''

    def send(self, live, name, seq, cooldown=32):
        live.bot.pending = []
        self.tag = live.action = 'def_' + name
        live.events.append(self.tag)
        self.keys = list(seq)
        self.cool = cooldown
        return self.keys.pop(0)

    def step(self, live, e):
        _, d, p, gap, dy, hp, enemy = e.hist[-1]
        old = e.hist[-2]
        prev, self.reserve = self.reserve, e.r[0x8446]
        blocked = d in (30,36) and prev is not None and self.reserve < prev <= 103
        stock = 1 <= e.r[0x84e2] <= 5
        own_wall = min(e.d.x,768-e.d.x) <= 64
        wall = min(e.p.x,768-e.p.x) <= 64
        s = face(e.p,e.d)
        self.cool = max(0,self.cool-1)
        self.crouch = self.crouch+1 if p in (21,23,35,36,37) else 0
        if p != old[2]:
            if p in (107,108): self.heavy = 100
            if p in (141,172): self.grab = 120
        self.heavy = max(0,self.heavy-1)
        self.grab = max(0,self.grab-1)
        b = live.bot
        if (not 0 < min(hp,enemy) <= max(hp,enemy) <= 103 or hp < old[-2]
                or d >= 250 or 70 <= d < 80 or live.string or live.route or live.head_chain
                or live.close_chain or live.jump_jab or live.super_keys or live.stock.ex
                or live.wall.exchange or live.mid.exchange or live.clark and live.clark.exchange
                or live.queue or live.wait or live.gc_wait or b.lock or b.age is not None):
            self.keys.clear()
            self.follow = None
            return
        if blocked and stock and own_wall and gap <= 80:
            self.follow = None
            return self.send(live,'cd',[514]*3)
        if self.keys:
            live.action = self.tag
            return self.keys.pop(0)
        if self.follow:
            name,left = self.follow
            self.follow = None
            if not stock and name == 'storm': return
            if left and d in (29,30,31,35,36,37):
                self.follow = name,left-1
                live.action = 'def_wait'
                return orient(self.guard,s)
            if gap <= (96 if name=='storm' and p==0 else 60) and abs(dy)<=4 and p < 250 and d <= 47 and not live.reply.active:
                if name == 'storm':
                    live.events.append('def_storm')
                    return live.combo('storm',e)
                return self.send(live,'tenchi',command('tenchi','C',s))
            return
        if self.tag=='def_ukemi' and old[1]==136 and d==0 and gap<=60 and p in (0,1,2,21,22,23):
            return self.send(live,'tenchi',command('tenchi','C',s))
        # Clark in the corner, 30..35 frames after 623A damage, before wake-up.
        # A crouch or a miss cannot satisfy the damage edge. Don't steal an active chain.
        if (d==128 and p==307 and wall and gap<=44 and len(e.hist)>=35
                and e.hist[-34][1]==128 and e.hist[-35][-1]>enemy==e.hist[-34][-1]):
            return self.send(live,'quake_stump',command('stump','C',s))
        if live.reply.active or live.cover or live.wake or self.cool: return
        # Keep blocking the jump-in. Commit only if Clark is still in reach.
        if blocked and p==117 and gap<=32:
            self.follow = ('storm' if stock else 'tenchi',17 if stock else 15)
            self.cool = 40
            self.guard = 64 if d==30 else 96
            live.action = 'def_wait'
            return orient(64 if d==30 else 96,s)
        if d not in (0,1,2,21,22,23,29,35,45,46,47): return
        if (p in (7,17,18,117,123) and gap<=117 and
                (p in (117,123) or gap<e.hist[-3][3])):
            if (wall and gap<=104) or (gap<=74 or p==123 and gap<=94):
                return self.send(live,'head',[orient(162,s)]*6,18)
            if 75<=gap<=117 and (p in (117,123) or gap>104) and d in (0,1,2,29,45,46,47) and not any(e.hist[-j][0]&48 for j in range(1,7)):
                return self.send(live,'5C' if p==117 and gap>=100 else '5D',
                                 [2 if p==117 and gap>=100 else 512]*3+[0,0],18)
        if abs(dy)>3 or gap>52: return
        if wall and self.crouch>=14 and gap<=44:
            return self.send(live,'stump',command('stump','C',s))
        if p in (1,46) and gap<old[3]:
            if self.grab:
                self.grab = 0
                return self.send(live,'outer',command('outer','B',s))
            if self.heavy and gap<=44:
                self.heavy = 0
                return self.send(live,'counter',command('counter','B',s))
            if own_wall and not stock and gap<=44:
                return self.send(live,'ukemi',command('ukemi','B',s))

