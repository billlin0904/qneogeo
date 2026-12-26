"""Read-only exports. Keep uncertain rows visible to the reviewer."""
from analysis18 import *
def export():
    levels=rows(R/'levels.csv')
    out=[]
    for z in levels:
        label={'upper':'上段','mid':'中段','low':'下段','conflict':'判定衝突','unknown':'未確認'}[z['level']]
        advice={'upper':'沿用原姿勢','mid':'站防','low':'蹲防'}
        choice=advice[z['level']] if z['active'] else ('單次證據，保留原策略' if z['n']==1 else '保留原策略')
        out.append(dict(角色=z['name'],角色碼=z['ch'],變體=z['ex'],ACT=z['act'],段次=z['stage'],判定=label,
                        防守策略=choice,納入表格=z['active'],有效配對=z['n'],站蹲均擋=z['upper'],僅站防=z['mid'],僅蹲防=z['low'],
                        無法判定=z['unknown'],大門P1=z['p1'],大門P2=z['p2'],原生CPU=z['cpu'],
                        最小距離=z['minGap'] if z['n'] else '',最大距離=z['maxGap'] if z['n'] else '',
                        最早接觸幀=z['first'] if z['n'] else '',最晚接觸幀=z['last'] if z['n'] else ''))
    output('defense_table_zh.csv',out)
    active=[z for z in levels if z['active']]
    multi=[z for z in active if z['stage']>1]
    total=Counter(z['level'] for z in active)
    return dict(tested=sum(z['n']+z['unknown'] for z in levels),confirmed=sum(z['n'] for z in levels),
                entries=len(levels),active=len(active),multi=len(multi),multi_forms=len({(x['ch'],x['ex']) for x in multi}),
                ambiguous=sum(z['level']=='conflict' for z in levels),missing=sum(z['n']==0 for z in levels),
                single=sum(z['n']==1 for z in levels),**total)
def plot(stats,ranks):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from matplotlib.font_manager import FontProperties
    from matplotlib.ticker import PercentFormatter
    font=FontProperties(fname='C:/Windows/Fonts/msjh.ttc')
    strong=FontProperties(fname='C:/Windows/Fonts/msjhbd.ttc')
    ink='#142b3e';slate='#52677a';up='#007568';down='#bc4629'
    data=sorted(ranks,key=lambda x:(-x['delta_pp'],-x['v18'],x['name']))
    fig=plt.figure(figsize=(13.4,15.8),facecolor='white')
    def write(x,y,label,size,color=ink,bold=False,ha='left'):
        fig.text(x,y,label,ha=ha,va='center',color=color,fontproperties=strong if bold else font,fontsize=size)
    s=stats['main'];lo,hi=stats['ci']
    write(.055,.963,'大門五郎   /   Level 8 全角色配對回歸',23,bold=True)
    write(.055,.929,'v1.7  與  v1.8     ·     每形態 100 局     ·     雙側各 50 局     ·     共 5,100 組相同開局',13,slate)
    write(.055,.884,f"{s['v17']/51:.2f}%   →   {s['v18']/51:.2f}%",24,bold=True)
    write(.48,.889,f"{s['delta_pp']:+.2f} 個百分點",17,up if s['delta_pp']>0 else down,True)
    write(.48,.866,f"開局群組 95% 信賴區間   {lo:+.2f} 至 {hi:+.2f} 個百分點",11,slate)
    write(.055,.831,'按勝場增減排列，先讀左欄。圓點為 v1.7，色條為 v1.8 相對變化。',12,slate)
    for x0,block in ((.049,data[:26]),(.534,data[26:])):
        w=.41
        ax=fig.add_axes([x0,.077,w,.71])
        ax.set_xlim(0,1);ax.set_ylim(25.7,-.6);ax.axis('off')
        for a,txt in ((.00,'對手'),(.366,'v1.7'),(.514,'v1.8'),(.90,'增減')):
            write(x0+w*a,.804,txt,10.5,slate,True)
        for j,x in enumerate(block):
            a=x['v17'];b=x['v18'];d=b-a
            tone=up if d>0 else down if d<0 else slate
            ax.axhline(j+.5,color='#e8edf1',linewidth=.6,zorder=0)
            def lbl(x,text,ha='left',c=ink,bold=False):
                ax.text(x,j,text,va='center',ha=ha,c=c,fontproperties=strong if bold else font,fontsize=11)
            lbl(.00,x['name'])
            lbl(.43,str(a),'right',slate)
            lbl(.59,str(b),'right',ink,True)
            lbl(.99,f'{d:+d}' if d else '0','right',tone,True)
            xx=lambda v:.627+v*.252/100
            ax.plot([xx(0),xx(100)],[j,j],c='#ebf0f3',lw=2,zorder=1)
            ax.plot([xx(a),xx(b)],[j,j],c=tone,lw=4,zorder=2,solid_capstyle='round')
            ax.scatter([xx(a)],[j],s=19,facecolors='white',edgecolors='#536978',linewidths=1.1,zorder=3)
    write(.055,.042,'單位為勝場，和局計未勝。各角色的差異只供探索，主比較採全部配對開局。',11,slate)
    fig.savefig(R/'comparison.png',dpi=150)
    plt.close(fig)
if __name__=='__main__':print(export())
