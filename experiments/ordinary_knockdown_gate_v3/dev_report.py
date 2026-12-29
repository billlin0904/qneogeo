from report import *
paragraph('# v3　53 家族開發集與交叉驗證','本檔只使用開發與校準資料。兩份策略已在新留出分岔前封存。開發集全部同名方案中，只有後滾欄的終局分數改變。')
for arm in ARM:
    sub=ROOT/arm
    g=read(sub/'dev_gate.json')
    p=read(sub/'policy.json')
    w=weight(p)
    score=np.asarray(p['weights'])@p['matrix']
    paragraph('## '+ARM[arm],f"建表地板 {P(min(score))}，由 {describe([k for k,v in zip(COLS,score) if v<=min(score)+1e-7])} 限制。")
    m0,m1=[mat(d/arm/'dev_matrix.csv') for d in (PREV,ROOT)]
    table(['候選','配比','v2 後滾','v3 後滾','後滾差 pp','v3 重鬼燒'],[[ACTIONS[m],P(w[m]),P(m0[m][7]) if m in m0 else '—',P(m1[m][7]),D(m1[m][7]-m0[m][7]) if m in m0 else '—',P(m1[m][5])] for m in w])
    table(['比較','平均最壞分差 pp [95% CI]','改善家族','改善中位數 pp','結果'],[[k,gain(d),str(d['improved'])+'/53',D(d['median']),Y(d['passed'])] for k,d in g['comparisons'].items()])
    paragraph(f"[完整矩陣]({arm}/dev_matrix.csv) · [凍結權重]({arm}/policy.json) · [逐家族結果]({arm}/dev_families.csv)")
paragraph('C 是依收益矩陣求出的配比，A 是舊普通擊倒模組，B 是同一候選庫均勻抽招。每折以 52 個家族重新建表，對留出的 1 個家族分別取各自最壞分數，按家族配對重抽 5,000 次。','若固定原本七招只改追擊，正常倒地 C−B 為 −2.05 點。加入提前屑風後為 −3.87 點，主要因均勻抽招的平均家族地板上升。獨立驗證另見最終報告。')
(ROOT/'development.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
