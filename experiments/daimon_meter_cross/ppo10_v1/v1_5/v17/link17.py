"""Shared live / FBNeo action scheduler. All timings are zero-based input frames."""
from roll import orient,command
from schema17 import ROWS,COLS,form
class Link:
    def __init__(self,row,sign,dt,at,reach):
        self.row,self.sign,self.dt,self.at,self.reach=row,sign,dt,at,reach
        self.n=0;self.hit=None;self.keys=[];self.jab=self.head=self.done=False
        self.label='start';self.end='';self.jab_gap=0
    def stop(self,why='stop'):
        self.done=True;self.label=why
        return orient(96,self.sign)
    def step(self,d,p,g,dy,hurt,damage,stock,facing):
        n=self.n;self.n+=1
        if hurt or d>=250 or 70<=d<80 or facing!=self.sign:return self.stop('break')
        if self.row=='guard':
            self.label='guard';self.done=n>=12;return orient(96,facing)
        if self.row=='stand_d':
            self.label=self.row;self.done=n>=2;return 512 if n<2 else 0
        block=26<=p<=39
        damage=damage and not block
        if self.keys:
            if d==209 and damage:self.head=True
            if (self.end=='hell' and len(self.keys)<=5 and not self.head) or block:return self.stop('no_head')
            key=self.keys.pop(0)
            if not self.keys:self.done=True
            return key
        if self.hit is None:
            self.label='jump_d'
            if d==123 and damage:self.hit=n-1
            elif n>=41 or (n>self.dt+2 and block):return self.stop('no_d')
            elif n<2:return orient(144,facing)
            elif self.dt<=n<self.dt+2:return 512
            else:return 0
        t=n-self.hit
        if block:return self.stop('block')
        if t<self.at:return 0
        self.label='2a'
        if t<self.at+4:return 33
        if d==80 and damage:
            self.jab=True;self.jab_gap=g
            if g>self.reach or abs(dy)>2 or self.row=='probe':return self.stop('jab_stop')
            self.end='hell' if 1<=stock<=5 else 'tenchi'
            self.label='3c_'+self.end
            self.keys=[orient(162,facing),*command(self.end,'C',facing)]
        if t>=28:return self.stop('no_jab')
        return 0


