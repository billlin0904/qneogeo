"""React to observed fireball startups only, without reading opponent inputs."""
from roll import face,orient
from jump_jab import JumpJab,jump_reply

# Travel-time fits measured in FBNeo. Pair is (intercept, frames per X).
FLIGHT={27:{153:(-10,.25),154:(-3,.15)},3:{161:(-9,.22),162:(4,.12)},16:{128:(-2,.25),129:(1,.16)},36:{128:(-1,.23),129:(1,.15)},12:{128:(-1,.25),129:(7,.15)},17:{128:(-7,.25),129:(0,.15)},13:{128:(0,.25),129:(9,.13)}}
def plan(ch,act,gap):
    origin,rate=FLIGHT[ch][act]
    if ch==3 and (act==161 and gap>152 or gap>212) or ch==17 and act==128 and gap>175:return 'brake',48
    if (55 if ch not in (12,13) else 79)<=gap<=(110 if ch==13 else 140):
        return 'jump',0
    if gap<80:return 'guard',0
    return 'ab',max(0,round(origin+rate*gap)-13)

def respond(live,e):
    _,d,p,g,y,h,k=e.hist[-1]
    b=live.bot
    ch=e.p.character
    if live.jump_jab is not None and getattr(live,'wave_jump',False):
        key=jump_reply(live,e)
        live.wave_jump=live.jump_jab is not None
        return key
    busy=(min(h,k)<=0 or d>=250 or 70<=d<80 or live.reply.active or live.route
          or live.string or live.head_chain or live.close_chain or live.super_keys
          or live.stock.ex or live.mid.exchange or live.wall.exchange or live.far
          or live.queue or live.cover or live.wait or live.gc_wait or live.jump_jab
          or b.lock or b.age is not None or b.action=='tenchi' and b.pending)
    if busy:
        live.wave=live.wave_brake=None
        return
    sign=face(e.p,e.d)
    brake=getattr(live,'wave_brake',None)
    live.wave_brake=None
    if brake:
        left,act,side=brake
        if (left>0 and sign==side and p in (act,0,21,22,23) and
                d in (0,1,2,21,22,23,29,35,46,47) and g>=150):
            live.wave_brake=left-1,act,side
            live.action='wave_brake'
            return 0
    pending=getattr(live,'wave',None)
    if pending:
        delay,side=pending
        live.wave=None
        if sign!=side or d not in (0,1,2,21,22,23,29,35,46,47):return
        if delay>0:
            live.wave=delay-1,side
            live.action='wave_wait'
            return 0
        live.action='wave_ab'
        live.events.append(live.action)
        # In AES, direction + AB from idle can produce far A. Neutral AB rolls forward.
        return 257
    if (p==e.hist[-2][2] or e.r[0x82d7] or p not in FLIGHT.get(ch,{})
        or d not in (0,1,2,21,22,23,29,35,46,47) or abs(y)>3 or g>260):return
    mode,delay=plan(ch,p,g)
    if mode=='guard':return
    live.watch=live.pursuit=None
    b.pending=[]
    live.events.append(f'wave_{mode}_start:{ch}:{p}:{g}:{delay}')
    if mode=='brake':
        live.wave_brake=delay-1,p,sign
        live.action='wave_brake'
        return 0
    if mode=='jump':
        live.jump_jab=JumpJab(sign)
        live.wave_jump=True
        return jump_reply(live,e)
    if delay:
        live.wave=delay-1,sign
        live.action='wave_wait'
        return 0
    live.events.append('wave_ab')
    live.action='wave_ab'
    return 257

