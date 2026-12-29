"""Plot game telemetry, not video timings. No interpolation beyond KO."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
import numpy as np
root=Path(__file__).resolve().parent
old=root.parent/'iori_daimon_corner_v4/one-20261227-211132-246219'
def read(r):
    with (r/'frames.csv').open() as f:
        return np.array([[int(z[k]) for k in ('frame','gap','daimon_hp','iori_hp')] for z in csv.DictReader(f) if int(z['frame'])>=1680]).T
orig=read(old)
fork=read(root/'fork01')
assert np.array_equal(fork[:,:107],orig[:,:107])
assert fork[0,-1]==2760 and orig[0,-1]==4268
def font(sz,b=False):
    return FontProperties(fname='C:/Windows/Fonts/msjh'+('bd' if b else '')+'.ttc',size=sz)
ink='#101e29'
gray='#617080'
gold='#ab5100'
teal='#006966'
fig=plt.figure(figsize=(12.4,7.55),facecolor='#fcfcfa')
def label(x,y,s,n=11,c=ink,b=False,align='left'):
    fig.text(x,y,s,fontproperties=font(n,b),color=c,ha=align)
label(.053,.935,'KOF ’98    /    八神 × 大門      •      同一開局，從 F1787 切換策略',11,teal,True)
label(.053,.871,'原局停在距離 134，新版在 50 幀後再次交手',21,ink,True)
label(.052,.82,'紅棕代表大門，藍綠代表八神。虛線是原版，實線是雙方啟用修正後的分岔。',11,gray)
for row,(l,r) in enumerate([(1,0),(2,3)]):
    ax=fig.add_axes([.092,.501-.355*row,.844,.229])
    ax.set_facecolor('#fcfcfa')
    ax.spines[:].set_visible(False)
    ax.set_xlim(1680,4268)
    ax.set_ylim((0,235) if not row else (-3,112))
    ax.set_yticks([0,67,134,201] if not row else [0,25,50,75,100])
    ticks=[1786,2200,2760,3300,3800,4268]
    ax.set_xticks(ticks,[f'F{n}' for n in ticks])
    ax.tick_params(length=0,pad=7,colors=gray,labelsize=10)
    ax.set_axisbelow(True)
    ax.yaxis.grid(c='#dfe3e6',lw=.8)
    for x in [1786,2760]:ax.axvline(x,lw=1.3,color='#a1a9b1')
    for k,c in ([(l,ink)] if not row else [(l,gold),(r,teal)]):
        ax.plot(orig[0],orig[k],color=c,lw=1.6,ls=(0,(5,3)),alpha=.63)
        ax.plot(fork[0],fork[k],color=c,lw=2.25)
        ax.scatter(fork[0,-1],fork[k,-1],color=c,s=32,clip_on=False,zorder=3)
    def inside(x,y,s,c):
        ax.text(x,y,s,color=c,fontproperties=font(11,True),va='center')
    if not row:
        inside(3050,158,'原版距離不變，持續 2,483 幀',gray)
        inside(2820,66,'新版在 F2760 結束',ink)
        label(.052,.755,'01    雙方水平距離',12,ink,True)
    else:
        inside(3400,82,'原版八神 94 HP',teal)
        inside(3400,38,'原版大門 50 HP',gold)
        inside(2830,20,'新版大門 12 HP',gold)
        inside(2830,3,'新版八神 0 HP',teal)
        label(.052,.400,'02    剩餘血量',12,ink,True)
label(.052,.044,'F1804  大門前 AB    /    F1836  八神近 C 反擊    /    F1902  大門跳 D 命中    /    F2760  大門逆轉',11,ink,True)
fig.savefig(root/'comparison.png',dpi=135)
