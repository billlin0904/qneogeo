"""Chart the audited aggregate data only. Use the KofAI environment."""
from humanstats21 import R,read
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D

def main():
    s=json.loads((R/'overall.json').read_text())
    ranks=read(R/'ranking.csv')
    fig=plt.figure(figsize=(12,7),dpi=160,facecolor='#f7f9fb')
    font=FontProperties(fname='C:/Windows/Fonts/msjhbd.ttc')
    navy,muted,gray,blue,orange,green='#142e44','#4d657b','#dae2e8','#476fa1','#c5592c','#047365'
    def txt(x,y,t,c=navy,n=11,align='left'):
        fig.text(x,y,t,ha=align,va='center',color=c,fontproperties=font,fontsize=n)
    def line(x0,x1,y,color=gray,w=1):
        fig.add_artist(Line2D([x0,x1],[y,y],transform=fig.transFigure,c=color,lw=w))
    txt(.05,.941,'大門 v2.1   /   相同 5,100 個開局的實戰比較',n=21)
    txt(.05,.886,'Level 8     51 種角色形態  ×  每側 50 局     ｜     勝率以全部對局為分母，和局不計勝',muted)
    colors=(blue,orange,green)
    versions=('v19','v20','v21')
    for x,v,c in zip([.05,.36,.67],versions,colors):
        m=s['metrics'][v]
        line(x,x+.276,.838,c,2.5)
        txt(x,.765,v[:2]+'.'+v[-1],c,15)
        txt(x+.266,.765,f"{m['wr']:.2f}%",c,25,'right')
        txt(x,.696,f"{m['w']:,} 勝   {m['l']:,} 敗   {m['draw']} 和",muted,11)
    line(.05,.946,.654)
    txt(.05,.61,'對 v2.0 勝場變化最大',n=14)
    txt(.505,.61,'v2.1 與前兩版的勝率差',n=14)
    # Show equal numbers from both tails. Display exact wins even in ties.
    order=sorted(ranks,key=lambda z:(int(z['v20_delta']),z['name']),reverse=True)
    for x,t,c in zip([.213,.287,.36,.438],['v1.9','v2.0','v2.1','增減'],[blue,orange,green,muted]):
        txt(x,.551,t,c,10,'right')
    for j,r in enumerate(order[:4]+order[-4:][::-1]):
        y=.497-j*.048
        if j==4:line(.05,.44,y+.025)
        txt(.05,y,r['name'],n=10)
        for x,v in zip([.213,.287,.36],versions):txt(x,y,r[v],green if v=='v21' else muted,10,'right')
        change=int(r['v20_delta'])
        txt(.438,y,f'{change:+d}',green if change>0 else orange,10,'right')
    diffs=[s['difference'][v] for v in versions[:2]]
    for j,(v,a) in enumerate(zip(['v1.9','v2.0'],diffs)):
        y=.536-.094*j
        txt(.505,y,f"對 {v}    {a['pp']:+.2f} pp",green,13)
        txt(.94,y,f"95% CI  [{a['lo']:+.2f}, {a['hi']:+.2f}]",muted,11,'right')
        txt(.505,y-.04,f"多贏 {a['gain']} 局，少贏 {a['lost']} 局，淨變化 {a['n']:+d} 勝",muted,10)
    line(.505,.946,.363)
    txt(.505,.32,'天地返   /   抓到與揮空次數',n=13)
    for j,(v,c) in enumerate(zip(versions,colors)):
        y=.267-j*.052
        m=s['metrics'][v]
        txt(.505,y,v[:2]+'.'+v[-1],c,11)
        txt(.684,y,f"抓到  {m['grab']:,}",navy,11,'right')
        txt(.794,y,f"揮空  {m['miss']:,}",navy,11,'right')
        txt(.94,y,f"空抓率  {m['miss_share']:.1f}%",muted,10,'right')
    line(.05,.946,.098)
    txt(.05,.053,'每形態 100 局。pp 為百分點。95% 區間以開局整群重抽 20,000 次，反映這批開局的變動。',muted,10)
    fig.savefig(R/'comparison.png')
    plt.close(fig)
if __name__=='__main__':main()
