"""Clark-only interception of the moving throw super, and roll recovery after 5D.
Use observations through this frame only. All keys use the current facing.
"""
from roll import face, orient
from jump_jab import JumpJab, jump_reply as original_jump_reply

JAB_REACH = 52
MOBILE = (0, 1, 2, 21, 22, 23, 29, 35, 45, 46, 47)

def bad_spacing(history):
    # Six-frame projection from the last three frames. Rising gap behind a
    # grounded retreat is different from an incoming hop at the same distance.
    _, d, p, gap, y, h, k = history[-1]
    if p not in (0, 1, 2, 21, 22, 23, 29, 35, 45, 46, 47) or abs(y) > 3:
        return False
    delta = gap - history[-4][3]
    return gap + 2 * max(-18, min(delta, 12)) > 100

def jab_hit(e):
    from schema17 import form
    from policy17 import table
    cfg=table().get(form(e.p.character,e.r[0x82d7]))
    reach=cfg[str(int(1<=e.r[0x84e2]<=5))]['reach'] if cfg else JAB_REACH
    _, d, p, gap, dy, own, hp = e.hist[-1]
    prev = e.hist[-2]
    return (d == 80 and 0 < hp < prev[-1] <= 103 and own == prev[-2]
            and not 26 <= p <= 39 and abs(dy) <= 2 and gap <= reach)

def jump_reply(live, e):
    j = live.jump_jab
    if (j is not None and j.hit is not None and not j.finish
            and e.d.animation == 80 and e.hist[-1][-1] < e.hist[-2][-1] and not jab_hit(e)):
        # The short jump can connect while the pushback makes 3C miss.
        live.events.append('stop17:jab_spacing')
        live.jump_jab = None
        live.action = 'jump_d_stop'
        return j.stop(e)
    return original_jump_reply(live, e)

class RushJump(JumpJab):
    def step(self, e):
        # Use a later D against the running super than the normal D4 probe.
        n = self.tick
        key = super().step(e)
        if self.hit is None and self.label == 'jump_d':
            if n == 16:
                return 0
            if n == 18:
                return 512
        return key

def free(live):
    b = live.bot
    return not (live.string or live.route or live.head_chain or live.close_chain or
                live.jump_jab or live.super_keys or live.stock.ex or live.mid.exchange or
                live.wall.exchange or (live.clark and live.clark.exchange) or live.far or
                live.queue or live.wait or live.gc_wait or b.lock or b.age is not None or
                live.reply.active or live.cover or getattr(getattr(live,'tac',None),'move',None))

def release(live):
    live.bot.pending = []
    live.watch = live.pursuit = None
    jd = getattr(live,'clark_jd',None)
    if jd:
        jd.tick = None
        jd.head = jd.hold = 0

def intercept(live, e):
    _, d, p, gap, dy, own, hp = e.hist[-1]
    # Landing 2A and the independent anti-air routine have different owners.
    # A missed or blocked 2A must not release the latter into an escaping jump.
    left_jab = e.hist[-2][1] in (80,81) and d not in (80,81)
    if left_jab:
        tail = list(e.hist)
        landing = any(z[1] in (117,123) for z in tail)
        hit = any(z[1] in (80,81) and z[-1] < prev[-1] and not 26 <= z[2] <= 39
                  for prev,z in zip(tail,tail[1:]))
        live.jab_recovery = 24 if landing and not hit else 0
    if getattr(live,'jab_recovery',0):
        live.jab_recovery -= 1
        if d >= 250 or p >= 250 or own < e.hist[-2][-2] or p in (7,8,17,18,117,123):
            live.jab_recovery = 0
        elif d in MOBILE and p in (11,12,13,14) and gap >= e.hist[-2][3] and free(live):
            if live.action != 'jab_reset':
                live.events.append('stop161:back_jump')
            release(live)
            live.action = 'jab_reset'
            return orient(96,face(e.p,e.d))
    if isinstance(live.jump_jab, RushJump):
        return jump_reply(live,e)
    if not (0 < min(own,hp) <= max(own,hp) <= 103 and own == e.hist[-2][-2]) or not free(live):
        return
    if p == 187 and gap >= 90 and d in MOBILE and abs(dy) <= 3:
        # Release down-back during the flash, otherwise the hop may not start.
        release(live)
        live.action = 'clark_flash_release'
        return 0
    # A jump from down-back straight out of wake-up can be swallowed.
    # Leave the existing later (60..82) punish in charge in that case.
    if (p == 189 and 84 <= gap <= 184 and d in MOBILE and abs(dy) <= 3
            and gap < e.hist[-2][3] and all(z[1] != 72 for z in list(e.hist)[-12:])):
        release(live)
        live.jump_jab = RushJump(face(e.p,e.d))
        live.events.append('rush161:jump')
        return jump_reply(live,e)
    if d == 108 and p in (52,53) and gap <= 46:
        # Buffer 2A at the end of a whiffed 5D. Attack the roll's exit,
        # independent of which side Clark is on after passing through us.
        tail = list(e.hist)[-27:]
        if (len(tail)==27 and all(z[1]==108 for z in tail) and
                tail[0][-1]==hp and any(z[2]==51 for z in tail)):
            release(live)
            live.events.append('roll161:jab')
            return live.combo('jab_tenchi',e)


