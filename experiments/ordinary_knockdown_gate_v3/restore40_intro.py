"""Restore the unrecorded beginning from BOTH signed-off players' actual input logs.
Read-only against the session. All generated files are separate from the OBS source.
"""
import os,sys,subprocess,csv,tempfile,json,shutil
from pathlib import Path
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",OMP_NUM_THREADS="1")
import play20 as p
import numpy as np
import pygame as pg
from play_live_lex import picture,OPENING,open_client,native,AudioCapture,fighters
from iori_live_v4_player import arc
from game_panel import Panel,PanelSeries,WIDTH
from p1_input_hud import draw
from wake_samples import WakeSamples
from global_evaluator_v1_3 import metered_profiles,EPSILON
from dataclasses import replace
here=Path(__file__).resolve().parent
base=here/"live"
src=base/"series/20261213-211922"
obs=Path("D:/OBS Videos/KOF98-v3-40-20261213-212033.mkv")
ff=shutil.which("ffmpeg")
def rows(path):
    with path.open(encoding='utf8',newline='') as f: return list(csv.DictReader(f))

def obs_target():
    img=subprocess.check_output([ff,'-loglevel','error','-i',str(base/'cut.mkv'),'-frames:v','1','-vf','crop=1303:960:47:0:exact=1,scale=304:224:flags=area','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
    return np.frombuffer(img,np.uint8).reshape(224,304,3).astype(np.float32)

def check(row,client):
    ram=client.ram()
    for i,(name,f) in enumerate(zip(('kyo','iori'),fighters(ram))):
        f=replace(f,hp=arc.health(f.hp,ram[0xA946+256*i],ram[0xD946+256*i]))
        for key in ('hp','x','y','animation','routine','hitstop'):
            if getattr(f,key)!=int(row[name+'_'+key]):
                raise ValueError((row['frame'],name,key,getattr(f,key),row[name+'_'+key]))
    assert ram[0xA83B]==int(row['timer_bcd'])
    return ram

def main():
    target=obs_target()
    matches=[None]+[rows(base/s) for s in ('match_20261213_212005_533305.csv','match_20261213_212033_679301.csv')]
    rounds=[None]+[rows(src/f'round-{i:02}.csv') for i in (1,2)]
    results=json.loads((src/'results.json').read_bytes())
    assert len(rounds[1])==1624 and len(rounds[2])==3058
    pg.display.init();pg.font.init()
    screen=pg.display.set_mode((912+WIDTH,756))
    panel=Panel()
    with tempfile.TemporaryDirectory(dir=base) as d,open_client(d,True) as client:
        tmp=Path(d)
        native(client)
        camera=AudioCapture()
        session=PanelSeries(tmp,0)
        session.winrate_hud=True
        profiles=metered_profiles(session)
        meter=WakeSamples(tmp,0,session.gamma,p.m.observed_act)
        client.load(OPENING)
        native(client)
        for _ in range(3):client.step(0,0)
        client.load(OPENING)
        native(client)
        comparisons=[]
        for row in rounds[2][:85]:
            client.step(int(row['kyo_pad']),int(row['iori_pad']))
            check(row,client)
            surface,_=picture(client.video_frame())
            img=pg.surfarray.array3d(surface).transpose(1,0,2).astype(np.float32)
            if int(row['frame'])==41:
                print('comparison',img.shape,target.shape,img.mean(),target.mean(),flush=True)
                pg.image.save(surface,str(base/'first41.png'))
                np.save(base/'check41.npy',img)
            mae=float(np.mean(np.abs(img[50:208]-target[50:208])))
            comparisons.append((round(mae,5),int(row['frame'])))
        print('R2 match by MAE',sorted(comparisons)[:6],flush=True)
        error,first=min(comparisons)
        assert 39<=first<=50 and error<24,(error,first)
        (base/'join_frame.json').write_text(json.dumps({'obs_start':.8,'game_frame':first,'error':error}),encoding='utf8')
        video=tmp/'video.mkv'
        cmd=[ff,'-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1278x756','-framerate','60','-i','pipe:0','-an','-filter_threads','2','-vf','scale=1826:1080:flags=bicubic:out_color_matrix=bt709,pad=1920:1080:46:0:black,format=yuv420p,setsar=1','-c:v','libx264','-threads','3','-crf','15','-preset','veryfast','-color_range','tv','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-g','120',str(video)]
        enc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        sound=bytearray()
        scores=[0,0,0]
        panel.last_result=None
        frames=0
        try:
            for number,limit in [(1,len(rounds[1])+95),(2,first-1)]:
                client.load(OPENING)
                native(client)
                meter.start(number)
                session.start(number)
                session.winrate_history=[(0,float(matches[number][0]['base_win_prob']))]
                for t in range(1,limit+1):
                    live=t<=len(rounds[number])
                    row=rounds[number][t-1] if live else None
                    pa,pb=(int(row['kyo_pad']),int(row['iori_pad'])) if live else (0,0)
                    camera.sound.clear()
                    client.step(pa,pb)
                    sound.extend(camera.sound)
                    surface,_=picture(client.video_frame())
                    if live:
                        check(row,client)
                        info=matches[number][t]
                        assert int(info['frame'])==t and int(info['iori_pad'])==pb
                        if (t-1)%8==0:panel.sample_frame(number,t,row['iori_decision'],int(row['distance']))
                        meter.step(*(int(row[key]) for key in meter.trace_keys))
                        mode=info['mode']
                        prob=float(info['base_win_prob'])
                        session.risk_budget=EPSILON[mode]
                        if session.stock_weights is not profiles[mode]:
                            session.stock_weights=profiles[mode]
                            session.panel=None
                        if session.winrate_history[-1][1]!=prob:session.winrate_history.append((t,prob))
                        session.winrate_frame=t
                        status=f"{mode}   Win {prob:.0%}   Risk {float(info['kill_risk']):.0%}   Corner {float(info['corner_score']):+.2f}"
                    phase='play'
                    if t>=len(rounds[number]):
                        if live:
                            scores[0]+=1
                            panel.last_result=results[number-1]
                            meter.finish()
                        phase='finish'
                        status='第 1 局　你贏了　 HP 63 – 0'
                    screen.fill((20,25,34))
                    screen.blit(pg.transform.scale(surface,(912,672)),(0,0))
                    panel.draw(screen,session,number,phase,scores,40,status,meter)
                    draw(screen,pa,number,40,scores,status)
                    enc.stdin.write(pg.image.tobytes(screen,'RGB'))
                    frames+=1
                print('verified round',number,min(limit,len(rounds[number])),flush=True)
        finally:
            enc.stdin.close()
            assert enc.wait()==0
        audio=tmp/'audio.raw'
        audio.write_bytes(sound)
        sample_rate=round((len(sound)//4)*60/frames)
        dst=obs.with_name("KOF98-v3-40-20261213-211922-Replay-opening.mkv")
        subprocess.run([ff,'-v','error','-n','-i',str(video),'-f','s16le','-ac','2','-ar',str(sample_rate),'-i',str(audio),'-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-metadata','title=KOF98 | R1 + R2 opening | verified input replay',str(dst)],check=True)
        print('DONE',dst,frames,len(sound),sample_rate,flush=True)
    pg.quit()
if __name__=='__main__':main()



