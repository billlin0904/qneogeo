from match import *
from pathlib import Path
conf=e.CONF
dll=Path.home()/'.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_menu/home.dll'
with tempfile.TemporaryDirectory() as td,e.FbneoClient(dll,conf['core']['path'],conf['rom']['path'],conf['system_dir'],td,capture_video=True) as c:
    e.native(c)
    r=e.memory(c)
    for sound in [False,True]:
        if sound:cap=e.AudioCapture()
        for name in ['duel03/120','fresh10/170','fresh10/171']:
            c.load(HERE/(name+'.state'))
            e.native(c)
            for f in range(4):
                if sound:cap.sound.clear()
                c.step(128,0)
                print('probe',name,sound,f,'video',c._video is not None,'audio',len(cap.sound) if sound else 0, 'x',e.fighters(r)[0].x)
