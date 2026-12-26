from with_wake import Live as Base
from roll import face,orient
from yamazaki_game import tenchi

class Live(Base):
    def _pad(self,e,decide):
        if e.p.character!=34 or e.d.character!=2:
            return super()._pad(e,decide)
        _,d,p,g,y,h,k=e.hist[-1]
        s=face(e.p,e.d)
        b=self.bot
        # Only the visible roll, spacing and our own recovery are used.
        # Do not try to mash C/D inside the captured animation.
        hist=list(e.hist)
        if d>=250 or min(h,k)<1:
            self.escape=[]
        if getattr(self,'escape',None):
            self.action=self.avoid_name
            return self.escape.pop(0)
        def avoid(name,pads):
            self.action=self.avoid_name=name
            self.events.append(name)
            self.lucky_keys=[]
            b.pending=[]
            self.escape=[orient(v,s) for v in pads]
            return self.escape.pop(0)
        if not (self.route or self.string or self.super_keys or self.head_chain or self.close_chain or self.stock.ex or self.reply.active or self.jump_jab or b.lock or self.queue or b.age is not None) and min(h,k)>0 and abs(y)<=4:
            if p==53 and g<=49:
                # A short up pulse is swallowed during crouch recovery.
                # Intercept the end of the roll with forward+C in either orientation.
                if d in (2,21,22,23):
                    return avoid('roll_counter_C',[130]*6)
                if d in (0,1):
                    return avoid('roll_hop_D',[16]*2+[0]*4+[512]*6)
                if d in (99,209) and hist[-3][2]==53 and hist[-4][2]!=53:
                    return avoid('roll_buffer',tenchi(1,True))
            if p==0 and g<=46 and d==37 and all(z[1]==37 for z in hist[-8:]) and any(z[2]==10 for z in hist[-36:]):
                return avoid('land_back_D',[80]*2+[0]*4+[512]*6)
        if (self.route or self.string or self.head_chain or self.close_chain or self.stock.ex
                or self.super_keys or self.reply.active or self.jump_jab or b.lock or self.queue or self.cover
                or self.gc_wait or self.wait or b.age is not None or d>=250 or 70<=d<80 or min(h,k)<1):
            self.lucky_keys=[]
            return super()._pad(e,decide)
        mobile=d in (0,1,2,21,22,23,24,26,45,46,47) or 27<=d<=38
        def guard(high=False):
            self.lucky_keys=[]
            b.pending=[]
            self.action='lucky_high' if high else 'lucky_low'
            return orient(64 if high else 96,s)
        if mobile:
            if p in (97,115) and g<=160:return guard()
            if p in (128,130,134,136,146,147,148,149,199,201,202,203,204):return guard()
            if p in (98,99,108,112,116) and g<=151:return guard()
            if p in (117,123,124,237) and g<=175:return guard(True)
        if getattr(self,'lucky_keys',None):
            if self.lucky_side==s:
                self.action='lucky_fast'
                return self.lucky_keys.pop(0)
            self.lucky_keys=[]
        if mobile:
            recent=[z[2] for z in list(e.hist)[-12:]]
            roll=p in (52,53) and g<=78 and (p==53 or g<=30)
            landing=p==10 and g<=58 and abs(y)<=5
            punish=p in (132,144) and g<=65 and abs(y)<=4
            # Buffer the command during the tail of blockstun, before the CPU can throw.
            blocked=sum(27<=z[1]<=38 for z in list(e.hist)[-14:])
            close=p in (0,1,2,21,22,23,10) and g<=58 and abs(y)<=4
            if close and d in (30,31,36,37) and blocked<10:return guard()
            if (landing or close) and g<=49 and p in (0,10) and d not in (30,31,36,37):
                self.action='lucky_check'
                b.pending=[]
                return orient(33,s)
            if roll or landing or punish or close:
                b.pending=[]
                self.lucky_side=s
                self.lucky_keys=tenchi(s,True)
                self.action='lucky_fast'
                self.events.append('lucky_fast_'+str(p))
                return self.lucky_keys.pop(0)
            if p in (21,22,23) and g<=160:return guard()
            if p in (140,142,144) or p in (51,52,53) and g<=155:return guard()
            if p==0 and g<=65 and 10 in recent:return guard()
        def safe():
            a=decide()
            if a==4 and (g>65 or p not in (0,1,2,46)):return 0
            if a==8 and (g>95 or p not in (0,1,2)):return 0
            return a
        key=super()._pad(e,safe)
        if mobile and self.action=='dash' and 95<=g<=190 and p in (0,1,2,21,22,23):
            return guard()
        return key
