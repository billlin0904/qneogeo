"""Daimon v1.7. Never reads CPU input or future frames."""
from lucky import Live as Parent
from roll import face,orient,command


class Live(Parent):

    radius=66
    def pad(self,e,decide):
        if e.d.character==2:
            from neutral17 import JumpGame
            if not hasattr(self,'jump17'):self.jump17=JumpGame(self)
            x=self.jump17.advance(self,e)
            if x is not None:return x
        return self.legacy(e,decide)

    def legacy(self,e,decide):
        if e.d.character==2:
            if e.p.character==11:
                from clark_confirm import intercept
                key=intercept(self,e)
                if key is not None:return key
            from tactical16 import Tactical
            if not hasattr(self,'tac'):self.tac=Tactical(self)
            key=self.tac.step(self,e)
            if key is not None:return key
            key=self.jump17.open(self,e)
            if key is not None:return key
        if e.d.character==2 and e.p.character==11:
            if getattr(self,'defense_enabled',True):
                from defense_counter import Counterplay
                if not hasattr(self,'counters'):self.counters=Counterplay()
                key=self.counters.step(self,e)
                if key is not None:return key
            from clark_probe_far import ClarkJD
            if not hasattr(self,'clark_jd'):self.clark_jd=ClarkJD()
            return self.clark_jd.pad(self,e,decide)
        from wave_guard import respond
        key=respond(self,e)
        if key is not None:return key
        return self.original_pad(e,decide)

    def original_pad(self,e,decide):
        if e.p.character!=36 or e.d.character!=2:return super().pad(e,decide)
        key=self.boss_pad(e,decide)
        # An expired parent chain can return None when HP is down to one.
        return orient(96,face(e.p,e.d)) if key is None else key
    def boss_pad(self,e,decide):
        _,d,p,g,y,h,k=e.hist[-1]
        s=face(e.p,e.d)
        b=self.bot

        if min(h,k)<1 or d>=250 or 70<=d<80 or self.route or self.string or self.head_chain or self.close_chain or self.reply.active or self.super_keys or self.stock.ex or b.lock or b.age is not None or self.mid.exchange or self.wall.exchange:
            self.buf_r=[]
            return super().pad(e,decide)
        free=d in (0,1,2,21,22,23,24,45,46,47)
        block=26<=d<=38
        hist=list(e.hist)
        def clear():
            self.pursuit=None;b.pending=[];self.omega.keys=[];self.omega.guard=0;self.buf_r=[]
        def defend(high=False):
            clear()
            self.action='boss_high' if high else 'boss_low'
            return orient(64 if high else 96,s)
        if free or block:
            if 480<=p<=519 or p in (159,172,174,115,88,90,97,98,99,108,112,116):
                return defend()
            if p in (117,120,121,122,123,124) or y< -6 and p<70:return defend(True)
            if p==79 and g>65:return defend()
        if getattr(self,'buf_r',None):
            if self.side_r==s:
                self.action='boss_counter'
                return self.buf_r.pop(0)
            self.buf_r=[]
        if free or block:
            recent=any(26<=z[1]<=38 or z[1] in (51,52,53) for z in hist[-17:])
            # Start the motion early against forward movement only.
            if g<=(79 if p in (1,45,46) else self.radius) and abs(y)<=4 and p in (0,1,2,10,21,22,23,45,46,47,53,54,79) and (recent or g<=55 or p in (1,45,46)):
                clear();self.side_r=s;self.buf_r=list(command('tenchi','A',s,hold=2))
                self.action='boss_counter';self.events.append(self.action+'_'+str(p))
                return self.buf_r.pop(0)
            if p in (51,52) or (p in (1,21,22,23) and g<=148):return defend()
        def safe():
            a=decide()
            # Suppress discretionary neutral 3C / jump D. Keep confirmed chains.
            if a in (7,8) or (a==4 and g>60) or (a==3 and g<170):return 0
            return a
        return super().pad(e,safe)






