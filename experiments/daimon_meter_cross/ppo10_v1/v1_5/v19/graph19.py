"""Visual summary of the three different denominators."""
from validation19 import R,rows
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
import json
def plot():
    cfg=json.loads((R/'overall.json').read_text());c=cfg['main']
    r=rows(R/'timing_options.csv')
    fonts=[FontProperties(fname='C:/Windows/Fonts/msjh'+suffix+'.ttc') for suffix in ('','bd')]
    dark='#162538';teal='#007362';grey='#71839a';line='#d9e1ea'
    fig=plt.figure(figsize=(12.8,7.2),facecolor='white')
    def label(x,y,txt,size,col=dark,bold=0):
        fig.text(x,y,txt,fontsize=size,color=col,va='center',fontproperties=fonts[bold])
    label(.06,.92,'大門 v1.9   /   逆向跳攻換防',23,bold=1)
    label(.06,.85,'左圖測換防時機，右圖核對實戰勝負。兩組測試分開計算。',13,grey)
    label(.06,.74,'2,163 次換防機會中的受創次數',15,bold=1)
    ax=fig.add_axes([.165,.15,.305,.53]);ax.set_xlim(0,320)
    for i,(name,z) in enumerate(zip(['原方向規則','立即反向','等 1 幀','等 2 幀','等 3 幀','等 4 幀','PPO 選擇'],r)):
        color=teal if i==6 else (dark if not i else '#a3b2c6')
        ax.barh(6-i,z['hurt'],height=.54,color=color)
        ax.text(-9,6-i,name,ha='right',va='center',fontproperties=fonts[int(i in (0,6))],color=dark,fontsize=12)
        ax.text(z['hurt']+6,6-i,str(z['hurt']),va='center',fontproperties=fonts[1],color=dark,fontsize=12)
    ax.set_axis_off()
    label(.555,.74,'Level 8   /   全角色 5,100 局配對',15,bold=1)
    for i,k in enumerate(('v18','v19')):
        x=.555+i*.195
        label(x,.638,'v1.'+k[-1],13,grey,1)
        label(x,.56,f"{c[k]/51:.2f}%",24,teal if i else dark,1)
        label(x,.488,f"{c[k]:,} 勝",13)
    lo,hi=cfg['ci']
    label(.555,.378,f"相差 {c['delta']:+d} 勝，{c['delta']/51:+.2f} 個百分點",16,bold=1)
    label(.555,.304,f"95% 區間 [{lo:+.2f}, {hi:+.2f}] 個百分點",12)
    label(.555,.234,f"未勝轉勝 {c['gained']} 局    勝轉未勝 {c['lost']} 局",12)
    label(.555,.164,f"實際改按 {c['touched']} 局，共 {c['events']} 次",12)
    label(.06,.067,'FBNeo   /   AES Level 8    ·    51 種形態    ·    每形態左右各 50 局    ·    和局計未勝    ·    依 50 組開局重抽 20,000 次',11,grey)
    fig.savefig(R/'comparison.png',dpi=135)
    plt.close(fig)
if __name__=='__main__':plot()
