"""Build a compact, reproducible reader's report from the frozen results."""
import common as c
from common import ROOT,PREV,read,get,put,digest,options,COLS,load
import numpy as np
from collections import Counter
from statistics import mean
from calibration_v3 import chase,contact
from lock import verify

ARM={'normal':'正常倒地','ab':'AB 受身'}
ACTIONS=dict(reference='舊版 A',low='下 B',hop_c='跳 C',throw='延遲屑風',early_throw='提前屑風',bait='收手防守',hop_d='跳 D',empty_low='空跳下 B',yuri='百合折',ab_dash='受身追近',ab_brake='微步收手',ab_wave='輕闇拂')
REPLY=dict(zip(COLS,'站防 蹲防 跳 站A 輕鬼燒 重鬼燒 前滾 後滾 延遲站A 模糊防守'.split()))
SET=dict(dev='開發',blind='新盲測',check='校準')
P=lambda v:f'{v*100:.2f}%'
D=lambda v:'0.00' if abs(v)<1e-12 else f'{v*100:+.2f}'
Y=lambda v:'通過' if v else '未過'
def gain(row):
    return D(row["gain"])+' ['+', '.join(D(v) for v in row['ci'])+']'
lines=[]
def paragraph(*text):lines.extend([*text,''])
def table(header,body):
    def row(a):return '| '+' | '.join(map(str,a))+' |'
    paragraph(row(header),row(['---']+['---:']*(len(header)-1)),*(row(q) for q in body))
def mat(path):
    return {r['action']:np.array([float(r[k]) for k in COLS]) for r in get(path)}
def weight(pol):
    return dict(zip(pol['options'],pol['weights']))
def describe(qs):
    return '、'.join(REPLY[q] for q in qs)
def local_evidence():
    paragraph('## 一、近 C 接段與追滾')
    collect=[]
    for arm in ARM:
        for kind in ('check','dev','blind'):
            rr=load(arm,kind)
            rr=[chase(z) for z in rr if z['mode']!='reference' and z['observed']=='back_roll']
            for name,rows in [('全部候選',rr)]+([('只看追近',[r for r in rr if r['mode']=='ab_dash'])] if arm=='ab' else []):
                collect.append([ARM[arm]+'・'+name,SET[kind],len(rows),sum(r['catch'] is not None for r in rows),sum(r['near'] for r in rows),
                    sum(r['full'] and r['forward_a'] for r in rows),sum(r['full'] and not r['forward_a'] for r in rows),
                    sum(r['early'] for r in rows),sum(r['interrupted'] for r in rows)])
    table(['路徑','樣本','觀測後滾','送 C','近 C 命中','五連','四連','提前 KO','命中後斷段'],collect)
    paragraph('後滾從 ACT 54–56 判讀，包含越身造成的滾動方向改變。近 C 命中距離 ≤47 才接前 A，否則直取消重葵花。五連為 ACT 98、179、142、146、150，四連省略 179。每次實傷核對京的 RUSH 計數，KO 幀容許清零。提前 KO 指連段未打完已終結。未送 C、揮空與被擋仍計入終局。校準和開發有重疊，各列不能相加。')
    paragraph('### 同一批 53 家族的改版效果')
    grouped=[];checks=[]
    for arm in ARM:
        m0,m1=[mat(d/arm/'dev_matrix.csv') for d in (PREV,ROOT)]
        def index(d):return {(e['family'],e['mode'],e['reply'],e['seed']):e for e in get(d/arm/'dev_scores.csv')}
        old,new=index(PREV),index(ROOT)
        for m in m0:
            a0,a1=[{z['family']:z for z in get(d/arm/'dev_branches.csv') if z['reply']=='back_roll' and z['mode']==m} for d in (PREV,ROOT)]
            diffs=[]
            for fam in a0:
                assert a0[fam]['hit_ram']==a1[fam]['hit_ram']
                val=[]
                for sd in range(1,9):
                    key=fam,m,'back_roll',str(sd)
                    val.append(float(new[key]['score'])-float(old[key]['score']))
                diffs.append(mean(val))
            assert np.isclose(mean(diffs),m1[m][7]-m0[m][7])
            ix=np.random.default_rng(980620).integers(0,53,(5000,53))
            ci=np.quantile(np.asarray(diffs)[ix].mean(axis=1),[.025,.975])
            hp=[mean(float(x['dealt']) for x in a.values()) for a in (a0,a1)]
            grouped.append([ARM[arm]+'・'+ACTIONS[m],f'{hp[0]:.2f} → {hp[1]:.2f}',P(m0[m][7]),P(m1[m][7]),D(mean(diffs)),f'[{D(ci[0])}, {D(ci[1])}]'])
            for k,j in enumerate(COLS):
                inds=[q for q in old if q[1:3]==(m,j)]
                checks.append(dict(arm=arm,action=m,reply=j,v2=m0[m][k],v3=m1[m][k],delta=m1[m][k]-m0[m][k],matched=len(inds),
                   changed_handoff=sum(old[q]['handoff']!=new[q]['handoff'] for q in inds),
                   changed_terminal_score=sum(float(old[q]['score'])!=float(new[q]['score']) for q in inds)))
    put(ROOT/'v2_v3_paired.csv',checks)
    table(['後滾腳本','局部傷害 HP','v2 終局','v3 終局','差值 pp','家族 95% CI'],grouped)
    paragraph('上表按京預先指定的後滾腳本分組，每招 53 家族 × 8 個相同續打種子。此處是開發集配對診斷。不同版本的盲測開局不同，不把兩批當配對。[全部同名方案與反應對照](v2_v3_paired.csv)')
    paragraph('## 二、屑風、百合折與第一關')
    comp=[]
    for split in ('dev','blind'):
        rows=load('normal',split)
        for mode in ('throw','early_throw'):
            outcomes=[]
            for col in ('stand','crouch','jump','jab','dp_c'):
                group=[z for z in rows if z['mode']==mode and z['reply']==col]
                outcomes.append(f"{sum(contact(x,'throw') for x in group)}/{len(group)}")
            comp.append([SET[split]+'・'+ACTIONS[mode],*outcomes,f"{mean(z['taken'] for z in group):.2f}"])
    table(['屑風實抓','站防','蹲防','跳','站 A','重鬼燒','遇重鬼燒平均掉血'],comp)
    paragraph('提前屑風在京起身 +16 預輸入，+21 仍在 ACT 72、距離 ≤52 且八神沒有停頓時送 6A。延遲版保留等起身再判斷的機會，兩者獨立建表。')
    cross=get(ROOT/'yuri_fixed_direction.csv')
    out=[]
    for split in ('dev','blind'):
        s=[r for r in cross if r['split']==split]
        crouch=[r for r in load('normal',split) if r['mode']=='yuri' and r['reply']=='crouch']
        out.append([SET[split],len(s),sum(r['cross']=='True' for r in s),sum(r['adaptive']=='dealt_guard' for r in s),sum(r['fixed']=='dealt' for r in s),sum(contact(r,'dealt',183) for r in crouch)])
    table(['百合折','總數','越身','自動轉向站防擋住','維持原方向被打','蹲防被打'],out)
    paragraph('收益矩陣的站防會跟著左右換邊。另由京從起身 +3 至 +40 固定原站防方向，只做局部對照，沒有拿這一欄求解。[逐例](yuri_fixed_direction.csv)')
    out=[]
    for arm in ARM:
        mech=read(ROOT/arm/'mechanics_gate.json')
        for mode in options(arm):
            out.append([ARM[arm],ACTIONS[mode],str(mech['counts'][mode])+'/228',P(mech['counts'][mode]/228),mech['support'][mode]])
        paragraph(f"**{ARM[arm]}** 共 {mech['branches']:,} 個校準分岔，{mech['checks']:,} 次方向核對、{mech['errors']} 次錯誤。各招在指定反應的執行率必須 ≥95%，至少三個家族支援，且收益表須存在不同最佳招。判定為{Y(mech['passed'])}。")
    table(['情境','招式','動作驗收','比例','支持家族'],out)
def stage2():
    paragraph('## 三、收益矩陣、凍結權重與第二關')
    for arm in ARM:
        m=mat(ROOT/arm/'dev_matrix.csv')
        pol=read(ROOT/arm/'policy.json')
        w=weight(pol)
        prev=weight(read(PREV/arm/'policy.json'))
        v=sum(w[k]*m[k] for k in w)
        paragraph('### '+ARM[arm],f"以 53 家族全部建表，表內地板 {P(min(v[:8]))}。下列終局分數單位為 %，後兩欄不參與配比求解。")
        table(['方案','v2 配比','v3 配比',*REPLY.values()],[[ACTIONS[k],P(prev[k]) if k in prev else '—',P(w[k]) if k in w else '—',*[f'{x*100:.2f}' for x in a]] for k,a in m.items()]+[['凍結 C','—','100%',*[f'{x*100:.2f}' for x in v]]])
        paragraph(f"[配比與求解矩陣]({arm}/policy.json)　SHA-256 `{digest(ROOT/arm/'policy.json')}`",f"[53 家族收益表]({arm}/dev_matrix.csv) · [新盲測收益表]({arm}/blind_matrix.csv) · [53 折明細]({arm}/dev_families.csv) · [16 家族明細]({arm}/blind_families.csv)")
    paragraph('### 逐家族驗收', 'A 是舊版普通倒地模組。B 對該路徑的候選均勻抽樣。C 只用八種表內反應，依最差、次差、平均分數依序最大化。留一法每折用其餘 52 家族重解，盲測才使用整批 53 家族的凍結配比。')
    rows=[];detail=[];changes=[];bottom=[]
    for arm in ARM:
        for split in ('dev','blind'):
            label=ARM[arm]+('・留一' if split=='dev' else '・盲測')
            g=read(ROOT/arm/(split+'_gate.json'))
            for ref,d in g['comparisons'].items():
                rows.append([label,ref,gain(d),f"{d['improved']}／{d['tied']}／{d['declined']}",D(d['median']),Y(d['passed'])])
                if split=='dev':
                    z=read(PREV/arm/'dev_gate.json')['comparisons'][ref]
                    changes.append([ARM[arm],ref,gain(z),gain(d),f"{z['improved']} → {d['improved']}"])
            for k,v in g['arms'].items():
                detail.append([label,k,P(v['mean_family_floor']),P(v['mean_exploitability']),P(v['floor']),describe(v['worst']),P(v['floor10']),f"{100*v['drop']:.2f}"])
            for fam in sorted(g['per_family'],key=lambda z:z['C-B'])[:3]:
                bottom.append([label,fam['family'][:10],describe(fam['C']['worst']),P(fam['B']['floor']),P(fam['C']['floor']),D(fam['C-B'])])
    table(['情境','比較','可利用度降幅 pp [95% CI]','進／平／退','中位數 pp','結果'],rows)
    paragraph('同一家族兩策略共用相同的最佳可達分數，故可利用度降幅等於各自最壞分數的差。兩組比較都要求區間下界大於零、嚴格過半家族改善且中位數為正。以下另列「先跨家族平均，再找最壞反應」的整體地板，避免與逐家族指標混用。')
    table(['情境','策略','平均家族地板','平均可利用度','整體地板','最弱反應','含表外地板','跌幅 pp'],detail)
    paragraph('### 53 折與上版對照','正常倒地由七招增加為八招，B 也隨之改變。AB 受身維持三招。')
    table(['情境','比較','v2 降幅 pp [95% CI]','v3 降幅 pp [95% CI]','改善數'],changes)
    paragraph('### 為什麼改好追滾，地板仍不動','同名方案在開發集逐家族、逐反應對照。正常倒地有 124 格、AB 受身有 35 格平均分數改變，全部落在後滾欄。正常倒地由站防、蹲防、跳與重鬼燒共同限制地板。AB 受身由跳和重鬼燒限制地板。後滾改善沒有改變這幾欄。','正常倒地提前屑風對站防得 84.43%，但對輕鬼燒只得 45.52%、重鬼燒 51.18%。求解後延遲屑風仍有 30.62%，提前版為零。AB 追近對後滾由 65.57% 升至 76.89%，對重鬼燒僅 46.46%，解出的追近比例小於 0.0001%。因此實戰若只依這兩個凍結配比抽選，幾乎看不到新選項。','以下為事後開發集消融。固定七招只換追滾，再加第八招提前屑風，分開看均勻 B 和求解 C。C 主要保護「全部家族平均後的弱項」，第二關以「每個開局各自的弱項」評量。兩者可能給出不同排序。[開發集拆解](development_attribution.csv)')
    attr=get(ROOT/'development_attribution.csv')
    table(['路徑','版本','招式數','建表地板','B 平均家族地板','C 平均家族地板','C−B pp','勝過 B'],[[ARM[x['arm']],{'v3_without_early_throw':'v3 去掉提前屑風'}.get(x['variant'],x['variant']),x['actions'],P(float(x['floor'])),P(float(x['mean_B'])),P(float(x['mean_C'])),D(float(x['vs_uniform'])),x['improved']+'/53'] for x in attr])
    paragraph('### C 相對 B 最弱的三個家族')
    table(['情境','家族前碼','C 最弱反應','B 地板','C 地板','差 pp'],bottom)
    paragraph('**例子**　新開局 1effd1132c 中，京受身後再後滾。追近在八個種子拿 8 分，微步收手和輕闇拂各拿 0 分。由於凍結策略幾乎只用後兩招，這一欄的混合分數接近零。另在正常倒地 46ea5c0e7d 對站防，提前屑風 8 分、延遲屑風 0 分，兩種屑風中只有延遲版在凍結配比裡有權重。這些是解釋失分的個案，各種子並非不同開局。[三個案例逐種子明細](example_cases.csv)')
    paragraph('各反應完整紀錄見 [正常留一](normal/dev_gate.json)、[正常新盲測](normal/blind_gate.json)、[AB 留一](ab/dev_gate.json)、[AB 新盲測](ab/blind_gate.json)。')
def stage3():
    paragraph('## 四、第三關變招測試','每條路徑 30 組，每組 100 對，靜態 C 和動態 D 共用同一個起始狀態、京腳本、抽樣亂數及續打種子。前半 40 次蹲防、10 次站防，後半 40 次重鬼燒、10 次站 A，各自打散。第 51 次切換。這項測試不含後滾，不能用來判定追滾帶來的收益。')
    rows=[];aud=[];fail=[]
    for arm in ARM:
        z=read(ROOT/arm/'stage3_gate.json')
        au=read(ROOT/arm/'stage3_audit.json')
        miss={'first50_ci_positive':'前 50 次區間下界','full_ci_positive':'全程區間下界','shock10_controlled':'衝擊期','recovery_within15':'恢復速度','observed_and_paired':'配對與安全審核','fixed_n_30':'固定樣本數'}
        fail.append(ARM[arm]+'未達門檻的項目為'+('、'.join(miss[k] for k,v in z['criteria'].items() if not v) or '無')+'。')
        for k,name in [('first50','1–50'),('shock10','51–60'),('last50','51–100'),('full','全程')]:
            d=z['phases'][k]
            rows.append([ARM[arm],name,P(d['static']),P(d['dynamic']),gain(d)])
        aud.append([ARM[arm],P(au['accuracy']),P(au['coverage']),P(au['mean_lambda']),au['same_action_pairs'],f"{z['recovery']['count']}/30",z['recovery']['median'] or '>50',f"{au['max_loss']*100:.3f}",f"{au['violations']}/{au['checked_columns']}"])
    table(['路徑','區間','靜態 C','動態 D','D−C pp [95% CI]'],rows)
    table(['路徑','辨識率','覆蓋率','平均 λ','同招對數','恢復','中位次數','最大預期損失 pp','違規'],aud)
    paragraph('正常倒地全程改善 0.98 點，但前半段區間下界為 0。計算時保留未四捨五入數值，顯示時將浮點運算造成的極微小負零記為 0.00。')
    paragraph('每組重新初始化，折扣 0.85，每類先驗 0.5，混合上限 0.45。4 點限制檢查的是建表矩陣逐欄期望值，單局輸贏仍會波動。辨識率是腳本與可見狀態標籤相符比例。恢復從變招後算，連續三個五次平均差 ≥0，最早第七次。若一直打平也符合這項判準。','前半及全程的配對 95% 區間下界須嚴格為正，第 51–60 次平均差 ≥−4 點，恢復中位數 ≤15，安全檢查須全過。兩階段分別按整家族與整組進行 5,000 次配對重抽，未納入重新選招或換對手族群的不確定性。',*fail)
    paragraph('### 哪些改招造成分差','下表按同一個亂數抽樣時，靜態和動態最後選到不同招式的配對分組，正負分是終局得分累計，並非百分點。未換招的配對全數同分。這是事後拆解，不能當成獨立檢定。')
    detail=[];sums=[]
    for arm in ARM:
        pairs=get(ROOT/arm/'stage3_pairs.csv')
        for k in ('crouch','stand','dp_c','jab'):
            vals=[q for q in pairs if q['script']==k]
            changed=[q for q in vals if q['dynamic_mode']!=q['static_mode']]
            sums.append([ARM[arm],REPLY[k],len(vals),len(changed),f"{sum(float(q['delta']) for q in vals):+.1f}"])
            for old,new in sorted({(q['static_mode'],q['dynamic_mode']) for q in changed}):
                zz=[q for q in changed if (q['static_mode'],q['dynamic_mode'])==(old,new)]
                detail.append(dict(arm=arm,reply=k,static=old,dynamic=new,n=len(zz),
                    static_score=sum(float(x['static_score']) for x in zz),dynamic_score=sum(float(x['dynamic_score']) for x in zz),net=sum(float(x['delta']) for x in zz)))
    put(ROOT/'stage3_switches.csv',detail)
    table(['路徑','京的腳本','配對數','改招對數','累計淨分'],sums)
    paragraph('正常倒地遇重鬼燒時，下 B 改跳 C 的 65 對多拿 14.5 分。AB 受身遇重鬼燒時，輕闇拂改微步收手的 126 對少拿 32 分。這一欄在開發集微步收手 65.09% 高於輕闇拂 56.13%，到新盲測則是 66.41% 低於 79.30%。這說明即使建表矩陣的風險預算全過，換開局也可能反向失分。','[逐招切換對照](stage3_switches.csv)')
    paragraph('[正常配對結果](normal/stage3_series.csv) · [AB 配對結果](ab/stage3_series.csv) · [正常混淆矩陣](normal/confusion.csv) · [AB 混淆矩陣](ab/confusion.csv)')
def main():
    verify()
    audit=read(ROOT/'audit_results.json')
    assert audit['data_consistent'] and all(audit[a]['freeze_before_blind_mtime'] for a in ARM)
    paragraph('# 重鬼燒後的普通擊倒賽局 v3', '**總驗收'+Y(audit['gate_passed'])+'。** 兩種落地各自驗收，前一關未過時後面的數字僅供診斷。所有變更只在獨立實驗目錄，實戰版未替換。')
    table(['條件','第一關執行','第二關 53 折','第二關新 16 家族','第三關變招'],[[ARM[a],Y(audit[a]['mechanics_passed']),*[Y(audit[a][k]['passed']) for k in ('lofo','holdout','adaptation')]] for a in ARM])
    paragraph('範圍限定八神重鬼燒 ACT 131 非致死擊倒、京版中無氣。正常倒地以京 ACT 72 為 +0。AB 受身以京 ACT 69 為 +0，八神只能依已出現的動作決策。兩條路徑用同批開局，沒有指定真人受身比例。每家族一個決策點，八神 P1 續打到 KO 或時間到，勝 1、平 0.5、負 0。')
    paragraph('### 先看結論','**動作改善明確，凍結配比幾乎沒變。** 新開局中，若指定受身追近，京再後滾時 16 次都追到近 C 並接完，終局分數 83.59%。但同一招對重鬼燒僅 34.38%。求解器幾乎不選受身追近，混合後對後滾只剩 56.11%。這兩個數字分別回答「指定這招能否打贏」與「讓 AI 自己選會怎樣」。','**第二關的問題在於跟均勻抽招 B 比較。** 新開局正常倒地相對舊版 A 的平均家族最壞分數改善 33.96 點，但對 B 為 −2.62 點，區間跨零。AB 受身對 A 改善 13.03 點，對 B 為 −11.84 點，95% 區間全為負。建議保留實戰版，下一輪把「看到後滾才追」和「還不知道對手要做什麼時先出哪一招」分開設計。需另外量測各方案能否在看到滾動後及時轉入追擊，不能把追近的分數直接填給其他方案。')
    local_evidence()
    paragraph('**校準例外**　快照 75e47f611d，八神在 P2，追滾近 C 命中距離 38。前 A 接通，重葵花第三段有出招但沒扣到血，京剩 2 HP。另做相同狀態直取消，第三段同樣沒中，京剩 7 HP。此例保留在統計中。[逐幀對照](calibration_outlier.csv)')
    stage2()
    stage3()
    paragraph('## 五、核對與重現')
    work=[]
    for k in ('dev','blind','dynamic_normal','dynamic_ab'):
        seq=[ln for ln in (ROOT/(k+'.progress')).read_text().splitlines() if ' pending ' in ln]
        fields=seq[0].split()
        work.append([dict(dev='開發矩陣',blind='新盲測矩陣',dynamic_normal='正常倒地變招',dynamic_ab='AB 受身變招')[k],fields[3],fields[5],fields[7]])
    table(['階段','交接狀態或批次','需續打','平行程序'],work)
    paragraph('矩陣共 69 × (9 + 4) × 10 × 8 = 71,760 筆終局計分。含分岔直接 KO、相同交接狀態及完整 40 幀上下文復用的種子分數。第三關共 6,000 對、12,000 筆計分。兩臂若交接雜湊和種子完全相同，使用同一次終局，故以上數字不代表獨立開局數。',f"新留出清單 SHA-256 `{digest(ROOT/'fresh/manifest.csv')}`。",f"規格封存 SHA-256 `{digest(ROOT/'seal.json')}`。",'[事前規格](protocol.md) · [新家族去重與採集](fresh/README.md) · [雙策略封存](frozen.json) · [獨立資料驗算](audit_results.json)','在本目錄執行 python -B run.py 可接續封存進度。需保留同機 v1、v2 依賴與快取。跑完後執行 python -B attribution.py、python -B yuri_check.py、python -B outlier.py、python -B audit_results.py 與 python -B report.py 重建診斷及報告。')
    (ROOT/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
if __name__=='__main__':main()
