"""Clark only. Probe from outside throw range. Use live position at touchdown."""
from roll import face,orient

class ClarkJD:
    minimum=105
    def __init__(self):
        self.tick=None
        self.up=False
        self.anti_cd=0
        self.hold=0
        self.head=0

    def pad(self,live,e,decide):
        d,p=e.d.animation,e.p.animation
        g=abs(e.p.x-e.d.x)
        edge=min(e.p.x,768-e.p.x)
        s=face(e.p,e.d)
        jumping=p in (3,4,7,8,11,12,15,16,17,18)
        grounded=p in (0,1,2,21,22,23,29,30,31,35,36,37)
        b=live.bot
        free=not (b.lock or b.age is not None or live.string or live.route or live.wait or
                  live.queue or live.head_chain or live.close_chain or live.super_keys or
                  live.cover or live.gc_wait or live.reply.active or live.stock.ex or live.jump_jab or
                  live.wall.exchange or live.mid.exchange or live.clark and live.clark.exchange)
        mobile=d in (0,1,2,21,22,23,45,46,47)
        if d>=250 or 70<=d<80 or min(e.p.hp,e.d.hp)<=0 or not free:
            self.hold=self.head=0
            self.tick=None
        self.anti_cd=max(0,self.anti_cd-1)
        if self.head and mobile and free:
            self.head-=1
            live.action='clark_wall_head'
            return orient(162,s)
        self.head=0
        # At long range only attack an incoming jump. A vertical hop stays outside 3C.
        incoming=p in (7,8,17,18) or g<e.hist[-3][3]
        if (free and mobile and edge<=64 and jumping and g<=(104 if incoming else 80)
                and not self.anti_cd and not live.wake):
            self.anti_cd=12
            self.tick=None
            self.hold=0
            b.pending=[]
            self.head=5  # Hold through input latency until the command normal starts.
            live.events.append('clark_wall_head')
            live.action='clark_wall_head'
            return orient(162,s)
        if self.tick is not None:
            if e.p.hp!=self.hp:
                self.tick=None  # Existing forward D hit confirm takes over.
            elif d==123 and p in (30,36) and not self.blocked:
                self.blocked=True
                live.events.append('clark_jd_block')
            elif d==10:
                self.tick=None
                self.hold=5
                b.pending=[]
                live.events.append('clark_probe_land')
        if self.hold and free:
            self.hold-=1
            if (mobile or d==10) and grounded and g<=46 and abs(e.hist[-1][4])<=3:
                self.hold=0
                live.events.append('clark_probe_2a')
                return live.combo('jab_hell' if 1<=e.r[0x84e2]<=5 else 'jab_tenchi',e)
            if (mobile or d==10) and (grounded or jumping or p in (31,37)):
                live.action='clark_probe_hold'
                return orient(64 if jumping else 96,s)
            self.hold=0
        def pick():
            a=decide()
            if a in (8,10) and (g<self.minimum or g>142 or jumping):
                live.events.append('clark_probe_brake')
                a=1 if jumping else 5 if g<=46 else 6 if 75<=g<=100 and grounded else 2 if g>142 else 0
            if a==6:
                from clark_confirm import bad_spacing
                if bad_spacing(e.hist):
                    live.events.append('spacing161:hold')
                    return 1
            return a
        mask=live.original_pad(e,pick) or 0
        up=bool(mask&16)
        if up and not self.up and mask&192 and live.action=='ppo_jump_d' and self.tick is None and not self.minimum<=g<=145:
            b.pending=[]
            live.events.append('clark_late_brake')
            live.action='clark_probe_hold'
            return orient(128 if g>145 else 96,s)
        if up and not self.up and mask&192 and live.action=='ppo_jump_d' and self.tick is None:
            self.tick=0
            self.blocked=False
            self.hp=e.p.hp
            live.events.append('clark_jd_start')
        self.up=up
        if self.tick is None:return mask
        t=self.tick
        self.tick+=1
        if t>60 or t>=6 and d not in (7,17,18,123):
            self.tick=None
        elif t in (4,5) and d in (7,17,18):
            if t==4:live.events.append('clark_jd_D4')
            live.action='clark_D4'
            return 512
        elif t in (16,17) and live.action=='ppo_jump_d':mask &= ~512
        return mask



