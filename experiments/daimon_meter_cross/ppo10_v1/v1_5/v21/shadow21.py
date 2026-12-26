"""Secondary stress test. All input comes from the player's original trace.
Stop at either real input EOF or in-game round end. Never create additional neutral frames.
"""
from human_test21 import *
from collections import Counter
from ast import literal_eval

@t.inference_mode()
def main():
    t.set_num_threads(1)
    net=ChainPolicy();net.load_state_dict(t.load(out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
    net.eval();neut=load_new();game=Neutral();belief=Belief()
    dest=ROOT/'human'
    with TemporaryDirectory() as tmp,client(tmp) as c,(dest/'continuous.csv').open('w',newline='') as out_file,gzip.open(dest/'continuous_trace.csv.gz','wt',newline='') as tf:
        tw=csv.writer(tf);tw.writerow('round frame kyo_pad daimon_pad kyo_hp daimon_hp kyo_act daimon_act kyo_x daimon_x timer_bcd stock action events'.split())
        w=csv.writer(out_file);w.writerow('round input_frames compared stopped_at kyo_hp daimon_hp n6 hurt6 loss6 jab stuffed grab miss picks observed adapted ab heavy punish'.split())
        ports(c);c.load(src/'opening.state');r=memory(c)
        for i in range(1,41):
            c.load(src/'opening.state');ports(c)
            for _ in range(3):c.step(0,0)
            e=Arena(c);e.r=r;e.p,e.d=fighters(r)
            e.hist=collections.deque([e.frame(0)]*40,maxlen=40)
            e.prev=False;e.block=e.tries=e.capture=e.damage=e.taken=e.hit=e.chip=e.f=0
            e.delay=0;e.enemy='guard'
            bot=New(net,9823+i,belief)
            game.pending=game.new.pending=game.old.pending=None
            rng=random.Random(9823+i)
            rows=read(i);hp=103;prev_d=prev_p=0
            cnt=Counter();end='input_eof';six_hurt=0;prev_a=''
            for frame,(y,_,_,_) in enumerate(rows,1):
                k=len(bot.events)
                x=act(bot,e,game,neut,rng)
                state=play(e,c,y,x)
                o,h,p,d,*_=state
                ev=bot.events[k:]
                tw.writerow((i,frame,y,x,*state,bot.action,ev))
                for s in ev:
                    if s.startswith('pick20:'):
                        cnt['pick']+=1;cnt['adapt']+=float(s.split(':')[-2])>0
                    elif s.startswith('obs20:'):cnt['obs']+=1
                    elif s.startswith('send20:'):cnt[s.split(':')[1]]+=1
                if p==236:
                    if p!=prev_p:cnt['6B']+=1;six_hurt=0
                    if hp>h:
                        cnt['hurt']+=1-six_hurt;six_hurt=1;cnt['loss']+=hp-h
                if d!=prev_d:cnt[d]+=1
                if bot.action=='block_2a' and prev_a!=bot.action:cnt['jab']+=1
                if d==80 and p==97 and h<hp and bot.action in ('block_2a','block_2a_stop'):cnt['stuffed']+=1
                hp=h;prev_d=d;prev_p=p;prev_a=bot.action
                if min(o,h)==0 or r[0xa83a]==r[0xa83b]==0:
                    end='game_end';break
            w.writerow((i,len(rows),frame,end,o,h,*[cnt[a] for a in ('6B','hurt','loss','jab','stuffed',155,194,'pick','obs','adapt','6AB','214D','punish')]))
            out_file.flush()
            print(i,frame,end,cnt['pick'],cnt['obs'])
if __name__=='__main__':main()
