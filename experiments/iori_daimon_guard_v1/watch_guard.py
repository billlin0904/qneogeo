"""Live viewer for the unchanged duel03 players. The display gets a row after both pads are committed."""
import contextlib
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from match import e, Iori, opening, duel, HERE, V, check, digest

pg = e.pg
SIZE = 1326, 776
FIELDS = 'round frame daimon_pad iori_pad original_pad rule daimon_action daimon_hp iori_hp daimon_act iori_act daimon_x iori_x gap before_gap before_act dealt taken block grabbed daimon_meter iori_meter time_bcd events'.split()
GOLD, CREAM, MUTED, RED = (255,214,112), (249,246,230), (200,195,177), (255,120,104)
NOTICE = dict(evade='擋跳 D 後　後跳 C', jab_block='下 B 被防　原地跳 C',
              ukemi='超受身接近　前跳 C', rush_grab='突進抓　後跳 C', step_down='前走轉蹲　後跳 C')
MOVES = dict(storm='嵐之山', storm2='續・切株返', storm3='根拔裏投', storm3max='MAX 續・天地返',
             ppo_jump_d='前跳 D', v17_jump_d='跳 D', tenchi='天地返', ppo_far_d='遠站 D', ppo_2a='下 A',
             stand_guard='站防', low_guard='蹲防', walk='步行', dash='前衝', head1='頭上揮擊', mid_head='頭上揮擊',
             corner_head1='版邊頭上揮擊', high_quake='地雷震', high_wait='等待追擊', throw_lock='投技鎖定',
             stun='受創硬直', air_guard='防空', far_ukemi='超受身', head_stump='切株返', early_d='跳 D 提早出腳',
             vs_throw_hop='小跳避投', vs_throw_low='下段牽制', cloud_land='抓雲投收招')

def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    tmp.replace(path)

class Show:
    def __init__(self, c, ram, path, stream):
        self.c, self.ram, self.path, self.stream = c, ram, path, stream
        self.rows = csv.writer(stream)
        self.rows.writerow(FIELDS)
        self.capture = e.AudioCapture()
        rate = self.capture.rate
        pg.display.init()
        pg.font.init()
        pg.mixer.init(rate, -16, 2, 512, allowedchanges=0)
        assert pg.mixer.get_init() == (rate, -16, 2)
        self.channel = pg.mixer.Channel(0)
        self.buf = bytearray()
        self.screen = pg.Surface(SIZE)
        maxw, maxh = pg.display.get_desktop_sizes()[0]
        scale = min(1, (maxw-30)/SIZE[0], (maxh-94)/SIZE[1])
        self.display = pg.display.set_mode(tuple(int(x*scale) for x in SIZE))
        pg.display.set_caption("KOF '98    /    DAIMON  v2.1    vs    IORI   +   THROW DEFENSE     •     10 ROUNDS")
        self.fonts = {s:pg.font.Font('C:/Windows/Fonts/msjhbd.ttc',s) for s in (17,20,23,25,30)}
        self.hud = e.HUD()
        self.scores = [0,0,0]
        self.total = self.samples = 0
        self.enc = shutil.which('ffmpeg')
        self.video = subprocess.Popen([self.enc,'-nostdin','-loglevel','error','-n','-f','rawvideo','-s','1326x776',
            '-pix_fmt','rgb24','-r','60','-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','18',
            '-threads','5','-pix_fmt','yuv420p',str(path/'screen.mkv')],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        self.audio = wave.open(str(path/'game.wav'),'wb')
        self.audio.setparams((2,2,rate,0,'NONE',''))
        print('LIVE',self.display.get_size(),pg.mixer.get_init(),flush=True)

    def start(self, n, prefetch):
        self.n = n
        self.prefetch = prefetch
        self.first = self.total + 1
        self.hud.reset()
        self.thrown = self.tenchi = self.block = self.evades = self.specific = 0
        self.note, self.color = '觀察大門動作', CREAM
        self.until = 0
        self.capture.sound.clear()
        self.clock = time.perf_counter()
        print('START',n,'video',self.first,flush=True)

    def text(self, s, x, y, size=20, ink=CREAM, right=False):
        a = self.fonts[size].render(s,True,ink)
        self.screen.blit(a,(x-a.get_width() if right else x,y))

    def writerow(self, row):
        # match.duel derives both seeds from its index. Only relabel the displayed round.
        row[0] = self.n
        self.rows.writerow(row)
        self.row = dict(zip(FIELDS,row))
        f,rule = row[1],row[5]
        self.block += row[18]
        self.thrown += row[19]
        self.tenchi += int(row[19] and row[9]==155)
        self.specific += int('far14:27-0' in row[-1])
        if row[19]:
            self.note = {155:'被天地返抓到',139:'空中被抓雲投',142:'倒地被切株返'}.get(row[9],'被投技抓到')
            self.until, self.color = f+60,RED
        elif rule in NOTICE:
            self.evades += 1
            self.note, self.until, self.color = NOTICE[rule], f+38, GOLD
        elif row[18]:
            self.note, self.until, self.color = '擋住跳 D', f+28, CREAM
        elif f>self.until:
            self.note,self.color = ('站防跳 D' if rule=='stand_jd' else '觀察大門動作'),CREAM
        d,i = row[7:9]
        self.hud.push(f,[i,d])
        self.end = min(i,d)==0 or self.ram[0xa83a]==self.ram[0xa83b]==0
        if self.end:
            winner = 1 if d>i else 0 if i>d else 2
            self.scores[winner] += 1
            self.hud.last_result = dict(winner=('Kyo','Iori','Draw')[winner],frames=f,round=self.n)
            self.outcome = ('八神勝','大門勝','平手')[winner]
        self.draw()
        if f==120 and self.n<10:
            self.prefetch()
        if f%60==0 or self.end:
            self.stream.flush()
        if f==280 or self.end:
            pg.image.save(self.screen,str(self.path/f'r{self.n:02}'/('result.png' if self.end else 'play.png')))

    def draw(self):
        for ev in pg.event.get():
            if ev.type==pg.QUIT or (ev.type==pg.KEYDOWN and ev.key==pg.K_ESCAPE):
                raise KeyboardInterrupt
        z = self.row
        f,d,i = z['frame'],z['daimon_hp'],z['iori_hp']
        self.screen.fill((13,15,19))
        self.screen.blit(pg.transform.scale(e.picture(self.c.video_frame())[0],(960,672)),(0,52))
        self.text('大門五郎   /   專屬打法      vs      八神庵   /   防摔版',20,9,23,GOLD)
        self.text(f'第 {self.n} / 10 局      {self.scores[1]}  :  {self.scores[0]}',934,9,23,GOLD,True)
        self.text(f'錄影中     /     F {f:04}      •      '+(self.outcome if self.end else '雙 AI 即時對戰'),20,733,23,GOLD)
        self.text(f'專屬遠距決策  {self.specific}',934,734,20,MUTED,True)
        self.hud.sample_frame(self.n,f,'對局中',z['gap'])
        self.hud.winrate_header(self.screen,960,self.hud,self.n,'finish' if self.end else 'play',self.scores,10)
        pg.draw.rect(self.screen,(26,25,23),(960,197,366,579))
        def pair(a,b,y,ink=CREAM):
            self.text(a,982,y,20,MUTED)
            self.text(b,1304,y,20,ink,True)
        for y in (305,453,689):
            pg.draw.line(self.screen,(86,75,53),(982,y),(1304,y))
        self.text('大門  P1',982,212,20,GOLD)
        self.text('八神  P2',1304,212,20,GOLD,True)
        self.text(f'{d:03} HP',982,248,25)
        self.text(f'{i:03} HP',1304,248,25,CREAM,True)
        self.text('大門   /   八神專屬打法',982,325,23,GOLD)
        act = z['daimon_action']
        self.text(MOVES.get(act,act)[:23],982,363,23)
        pair('雙方持氣',f"{z['daimon_meter']}   /   {z['iori_meter']}   顆",411)
        self.text('八神   /   防摔判斷',982,471,23,GOLD)
        self.text(self.note,982,508,23,self.color)
        pair('擋住跳 D',str(self.block),562)
        pair('避投出手',str(self.evades),601)
        pair('被摔  /  其中天地返',f'{self.thrown}   /   {self.tenchi}',640)
        self.text('本局結束' if self.end else '即時判斷',982,716,20,GOLD)
        self.text(self.outcome if self.end else f"距離   {z['gap']}",1304,716,20,CREAM,True)
        if self.display.get_size()==SIZE:
            self.display.blit(self.screen,(0,0))
        else:
            pg.transform.smoothscale(self.screen,self.display.get_size(),self.display)
        pg.display.flip()
        sound = self.capture.sound
        self.buf.extend(sound)
        self.audio.writeframesraw(sound)
        self.samples += len(sound)//4
        self.clock += len(sound)/(4*self.capture.rate) if sound else 1/60
        sound.clear()
        if len(self.buf)>=9600 and self.channel.get_queue() is None:
            block = pg.mixer.Sound(buffer=bytes(self.buf))
            self.buf.clear()
            if self.channel.get_busy():self.channel.queue(block)
            else:self.channel.play(block)
        self.video.stdin.write(pg.image.tobytes(self.screen,'RGB'))
        self.total += 1
        now = time.perf_counter()
        if self.clock>now:time.sleep(self.clock-now)
        elif now-self.clock>.1:self.clock=now

    def finish(self):
        self.audio.close()
        self.video.stdin.close()
        assert self.video.wait()==0
        pg.quit()
        if self.total and self.samples:
            ratio = self.samples/self.capture.rate*60/self.total
            save(self.path/'recording.json',dict(frames=self.total,samples=self.samples,rate=self.capture.rate,speed_ratio=ratio))
            subprocess.run([self.enc,'-nostdin','-loglevel','error','-n','-itsscale',str(ratio),
                '-i',str(self.path/'screen.mkv'),'-i',str(self.path/'game.wav'),'-c:v','copy','-c:a','aac','-b:a','192k',
                '-movflags','+faststart',str(self.path/'Daimon-vs-Iori-Guard.mp4')],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
            print('SAVED',self.total,self.samples,flush=True)

@e.t.inference_mode()
def main(dest, lag0):
    check()
    e.t.set_num_threads(1)
    src = json.loads((HERE/'duel03/source.json').read_text())
    for p in [HERE/name for name in ('guard.py','ground.py','worker.py','match.py')]+[V/'live21.py',V/'results/frozen.txt',V.parent/'special/iori_adapter.py']:
        assert digest(p)==src[p.name],p
    assert src['variant']==sys.argv[2]=='ground'
    conf=e.CONF
    for key in ('core','rom','runtime','level8_menu_evidence'):
        assert digest(Path(conf[key]['path']))==conf[key]['sha256']
    net=e.ChainPolicy()
    net.load_state_dict(e.t.load(e.out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
    net.eval()
    neutral=e.load_new()
    dll=Path.home()/'.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_menu/home.dll'
    dest.mkdir()
    save(dest/'source.json',dict(src,viewer=digest(Path(__file__))))
    prior={digest(p) for root in (HERE,V.parent/'special') for p in root.glob('*/*.state')
           if (p.parent/'results.json').exists()}
    with tempfile.TemporaryDirectory() as td,e.FbneoClient(dll,conf['core']['path'],conf['rom']['path'],conf['system_dir'],td,capture_video=True) as c:
        e.native(c)
        r=e.memory(c)
        plan=[]
        for lag in range(lag0,lag0+10):
            opening(c,r,lag)
            state=dest/f'{lag}.state'
            c.save(state)
            fingerprint=digest(state)
            assert fingerprint not in prior
            prior.add(fingerprint)
            ix=lag-119
            plan.append(dict(game=len(plan)+1,lag=lag,ix=ix,state=fingerprint,daimon_seed=9823+ix,iori_seed=29100+ix))
        save(dest/'schedule.json',plan)
        results=[]
        with (dest/'frames.csv').open('x',newline='') as stream,contextlib.ExitStack() as children:
            workers={}
            def start(n):
                row=plan[n-1]
                workers[n]=children.enter_context(contextlib.closing(Iori(dest/f'r{n:02}',row['iori_seed'])))
            start(1)
            show=Show(c,r,dest,stream)
            try:
                # Installing the native audio callback renegotiates AV timing. Prime it
                # before loading the first start, without making any controller calls.
                for _ in range(4):
                    c.step(0,0)
                assert show.capture.sound and c._video is not None
                for item in plan:
                    n=item['game']
                    worker=workers[n]
                    worker.ready()
                    c.load(dest/f"{item['lag']}.state")
                    e.native(c)
                    show.start(n,lambda:start(n+1))
                    result=duel(c,r,net,neutral,dest,item['ix'],worker,show)
                    assert result['lag']==item['lag'] and result['daimon_seed']==item['daimon_seed']
                    assert result['specific']==show.specific and result['throw']==show.thrown
                    result.update(game=n,video_first=show.first,video_ko=show.total)
                    results.append(result)
                    save(dest/f'r{n:02}'/'result.json',result)
                    save(dest/'results.json',results)
                    print('RESULT',result,flush=True)
                    # The control trace stops at the verdict. Keep the authentic KO and audio in the video.
                    for k in range(96 if n!=10 else 180):
                        c.step(0,0)
                        show.draw()
            finally:
                show.finish()

if __name__=='__main__':
    assert len(sys.argv)==4 and 130<=int(sys.argv[3])<=190
    main(HERE/sys.argv[1],int(sys.argv[3]))
