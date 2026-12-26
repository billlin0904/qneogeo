"""Summary graphic. Counts always share a denominator within each pair."""
import json,csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle
def chart():
    d=Path(__file__).resolve().parent/'results'
    s=json.loads((d/'overall.json').read_text())
    h=json.loads((d/'human_stats.json').read_text())
    ranks=list(csv.DictReader((d/'ranking.csv').open(encoding='utf-8-sig')))
    fonts=[FontProperties(fname='C:/Windows/Fonts/msjh'+w+'.ttc') for w in ('','bd')]
    navy='#14293d';slate='#53697d';grey='#9aaebe';teal='#067767';rust='#b84726';rule='#d6dfe5'
    fig=plt.figure(figsize=(13.8,7.65),facecolor='white')
    def label(x,y,msg,size=13,color=navy,bold=0,align='left'):
        fig.text(x,y,msg,fontproperties=fonts[bold],fontsize=size,va='center',ha=align,color=color)
    def rect(x,y,w,h,c):
        fig.add_artist(Rectangle((x,y),w,h,color=c,lw=0,transform=fig.transFigure))
    label(.043,.942,'大門 v2.0  /  前 AB 反抓與多段防守',23,navy,1)
    label(.955,.941,'KOF 98     •     LEVEL 8     /     5,100 局配對',13,slate,1,'right')
    rect(.044,.893,.91,.002,navy)
    label(.044,.838,'全角色勝率',14,slate,1)
    label(.044,.764,f"{s['v19']/51:.2f}%  →  {s['v20']/51:.2f}%",25,navy,1)
    label(.444,.838,'勝率差與 95% 信賴區間',14,slate,1)
    l,r=s['ci']
    label(.444,.764,f"{s['delta']/51:+.2f} pp",25,rust if s['delta']<0 else teal,1)
    label(.605,.766,f"[{l:+.2f}, {r:+.2f}]",14,slate)
    label(.801,.838,'勝負翻轉',14,slate,1)
    label(.801,.765,f"{s['gained']} 轉勝  /  {s['lost']} 失勝",14,navy,1)
    rect(.044,.703,.91,.0015,rule)
    label(.044,.652,'真人京重播  /  同局面換按鍵',16,navy,1)
    label(.044,.601,'長條代表事件次數，灰色 v1.9，綠色 v2.0。',11,slate)
    for n,(tag,a,b) in enumerate([('前 B 受傷',46,24),('下 A 被下 B 搶招',35,0),('天地返揮空',42,9),('天地返抓到',37,35)]):
        y=.515-.108*n
        label(.044,y,tag,12,navy,1)
        for c,value,dy in [(grey,a,.018),(teal,b,-.018)]:
            rect(.201,y+dy-.011,.22*value/50,.022,c)
            label(.211+.22*value/50,y+dy,str(value),12,teal if c==teal else slate,1)
    label(.044,.101,'前 B 取第 23–40 局的 77 次起手。其餘取全 40 局。',10.5,slate)
    label(.044,.062,'分岔共用京的原始輸入，無法推算真人勝率。',10.5,slate)
    rect(.482,.057,.001,.593,rule)
    label(.517,.652,'Level 8  /  角色別勝數變化',16,navy,1)
    label(.517,.601,'各 100 局，列出減少與增加最多的各 4 種形態。',11,slate)
    vs=sorted(ranks,key=lambda r:int(r['delta']))
    chosen=vs[:4]+vs[-4:][::-1]
    for n,z in enumerate(chosen):
        y=.533-n*.059
        a,b=int(z['v19']),int(z['v20']);delta=b-a
        label(.517,y,z['name'],12,navy,1)
        label(.723,y,f'{a}  →  {b}',11,slate,0,'right')
        w=.00228*delta;c=teal if w>0 else rust
        rect(.882+min(0,w),y-.012,abs(w),.024,c)
        label(.96,y,f'{delta:+d}',12,c,1,'right')
    rect(.882,.094,.0008,.47,rule)
    label(.518,.055,'勝率差單位為百分點。信賴區間按 50 個開局整群重抽。',10.5,slate)
    fig.savefig(d/'comparison.png',dpi=142)
    plt.close(fig)
if __name__=='__main__':chart()
