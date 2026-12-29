"""Build a local report from the actual traces. W is Iori's perspective."""
import json,csv,collections,itertools
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'iori_daimon_guard_v1'/'fresh10_live'
PAIR=ROOT/'finalpairs'
SHOW=ROOT/'show10'
def read(f):return json.loads(f.read_text(encoding='utf8'))
def rows(f):
    with f.open(encoding='utf8') as fh:return list(csv.DictReader(fh))
def sumcol(rr,k):return sum(int(v[k]) for v in rr)
def stats(path):
    games=[read(r) for r in sorted(path.glob('r*/result.json'))]
    assert len(games)==10
    verify=read(path/'verified.json')
    wins=collections.Counter(g['result'] for g in games)
    s=collections.Counter()
    for g in games:s.update({k:v for k,v in g.items() if type(v)==int})
    grabs=rows(path/'grabs.csv')
    assert len(grabs)==s['throw']
    s=dict(s)
    s['caught']=sum(x['daimon_act'] not in ['173','176'] or x['action'] not in ['storm2','storm3','storm3max'] for x in grabs)
    s['record']=f"{wins['W']} 勝 {wins['L']} 敗"+(f" {wins['D']} 和" if wins['D'] else '')
    assert s['frames']==verify['verified_frames']
    if path!=OLD:
        events=[json.loads(line) for n in range(1,11) for line in (path/f'r{n:02}/bayes.jsonl').read_text().splitlines()]
        a=rows(path/'posterior.csv'); b=rows(path/'wall.csv');head=rows(path/'heads.csv')
        s.update(dict(flips=sumcol(a,'changed_draw'),head30=sumcol(b,'head30'),grab30=sumcol(b,'grab30'),trigger=len(b),
             other=len(head),neutral=sum(x['last_rule']=='jab_block' and int(x['x']) not in range(81,688) for x in head),
             max_w=max((float(r['weight']) for r in a),default=0),max_r=max((float(r['worst_loss']) for r in a),default=0),
             labels='、'.join(f'{k} {v} 次' for k,v in collections.Counter(z['label'] for z in events if z['event']=='observe').items())))
        assert len(a)==s['corner'] and sumcol(a,'changed_pi')==s['changed']
        assert sum(g['changed_draws'] for g in verify['games'])==s['flips']
    else:
        tape=rows(path/'frames.csv')
        s['other']=sum(x['daimon_act']=='209' and int(x['taken'])>0 for x in tape)
        ref=[x for x in rows(ROOT/'comparison.csv') if x['variant']=='v1']
        s['trigger']=len(ref)
        s['head30']=sumcol(ref,'head30')
    return s,games

def report():
    old,og=stats(OLD);p,pg=stats(PAIR);s,sg=stats(SHOW)
    matrix=read(ROOT/'policies.json');verify=read(ROOT/'audit_matrix.json')
    arm=rows(ROOT/'comparison.csv')
    print(old,p,s)
    text=['# 八神版邊防摔 v2｜對 AI 大門專屬打法','',
    f"八神在全新 10 場取得 **{s['record']}**。版邊兩種後跳訊號出現 {s['trigger']} 次，往後 30 幀有 {s['head30']} 次被頭上揮擊打中、{s['grab30']} 段被抓。另有其他起跳或追擊受傷，詳見[所有頭上揮擊扣血幀](show10/heads.csv)。",
    '', '[觀看十章有聲 MP4](show10/Iori-Corner-v2-vs-Daimon-10.mp4) ｜ [逐局時間與投技索引](show10/summary.md) ｜ [實戰逐幀按鍵](show10/frames.csv) ｜ [策略程式](policy.py)','',
    '## 改了哪兩種起跳','',
    '限大門 P1 對八神 P2。八神背牆、世界 X 在 80 以下或 688 以上時，攔截原本擋跳 D 後的後跳及大門前走轉蹲時的後跳。擋跳 D 後先守 1 幀。大門仍走近時，保留防守並觀察蹲轉站的投技前兆。若已看到頭上揮擊 ACT 209 則守住。剛看到投技揮空 ACT 194 再轉蹲時，先鬆方向 1 幀，避免連按後方向觸發後撤步。',
    '', '大門已轉 ACT 21 且近期沒有投技揮空時，進入跳躍子賽局，選擇方向和出招時機。其餘模糊局面由完整賽局選擇。這個分流是依對手動作設計的規則，ACT 21 不能保證下一招是哪招。下 B 被防之後的原地跳、其他中立跳躍與版中打法仍沿用舊版。兩邊的 PPO 權重都沒改，舊版與舊錄影分開保留。',
    '', '## 先固定大門的原按鍵，單獨換八神這一次選擇','',
    '先用原版輸入還原 30,822 幀與 55 個出手前存檔。每個存檔重放兩次，只在新版讓防摔邏輯接管這次反應，之後回到原八神按鍵。時間窗自選招幀開始，遇 KO 提早停止。這些是分岔窗口的合計，可能重疊，不能當成十場完整傷害。','',
    '|版本|局面數|30 幀內被頭上揮擊打中|30 幀內被抓|60 幀內八神損血|60 幀內大門損血|','|---|---:|---:|---:|---:|---:|']
    for version in ['v1','v2']:
        rr=[x for x in arm if x['variant']==version]
        assert len(rr)==55
        text.append(f"|{version}|{len(rr)}|{sumcol(rr,'head30')}|{sumcol(rr,'grab30')}|{sumcol(rr,'taken60')}|{sumcol(rr,'dealt60')}|")
    text+=['','|原局|觸發幀|距離|新版處理|90 幀損血，舊 → 新|210 幀損血，舊 → 新|','|---:|---:|---:|---|---:|---:|']
    for x,y in zip(arm[::2],arm[1::2]):
        assert x['game']==y['game'] and x['frame']==y['frame']
        if x['head30']=='1':
            name='先鬆方向再防' if 'guard' in y['move'] else '先防守等前兆'
            text.append(f"|{x['game']}|F{x['frame']}|{x['gap']}|{name}|{x['taken90']} → {y['taken90']}|{x['taken210']} → {y['taken210']}|")
    text+=['','三個案例都保住了前 90 幀。回到原先後續按鍵後仍有損血。[全部 55 組對照](comparison.csv) ｜ [第 8 局原版](F2371_v1.csv) ｜ [第 8 局新版](F2371_v2.csv)',
    '', '## 雙方即時重選的完整對局','',
    '|組別|八神戰績|幀數|版邊觸發|其中 30 幀內被頭上揮擊打中|全場 ACT 209 扣血幀|投技受創段數|合併嵐之山後|其中天地返 ACT 155|大門專屬選招|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,z in zip(['原十局','同開局新版','全新開局新版'],[old,p,s]):
        text.append(f"|{name}|{z['record']}|{z['frames']:,}|{z['trigger']}|{z['head30']}|{z['other']}|{z['throw']}|{z['caught']}|{z['tenchi']}|{z['specific']}|")
    text+=['', '完整對局用 FBNeo 重播查核雙方 ACT、HP、X、格擋、被抓、八神送鍵與每筆後驗。投技按八神進入 ACT 400–499 計入，含空中抓投及倒地追加。大門的對八神遠距矩陣代碼為 27-0。上表的 30 幀欄只計改動的兩種版邊訊號，全場欄另含起跳、地面受擊或連段追擊。','',
        '同開局讓雙方重新決策後，第 4 局 F1683 與第 7 局 F2224 選守或下 A 都被天地返抓到。第 10 局 F2354 下 B 被防後原地跳，在 F2376 被頭上揮擊命中。這條獨立分支還有風險。原十局曾用來調整出手時機，屬開發回歸，勝率不能當成獨立效力證明。新十局換了開局與雙方種子，沒有同開局舊版對照。','',
        '|局|舊版八神|同開局新版八神|新開局八神|新局大門／八神 HP|新局選招／觀測|','|---:|---|---|---|---:|---:|']
    trans={'W':'勝','L':'敗','D':'和'}
    for x,y,z in zip(og,pg,sg):
        text.append(f"|{x['game']}|{trans[x['result']]}|{trans[y['result']]}|{trans[z['result']]}|{z['daimon']}／{z['iori']}|{z['corner']}／{z['seen']}|")
    text+=['','## 收益矩陣與納許解','',
    '取較早的 duel03 十場 27,885 幀中的 61 個獨立出手存檔，與前輪 55 個存檔雜湊無重疊。兩種訊號各分近距離（≤50）和外距離（>50）。各測 12 種八神反應、6 組大門指令、每組 4 個時機，合計 17,568 次分岔。收益為 90 幀內大門損血減八神損血，提前 KO 就結算。雙方完招後回防。每個完整矩陣 9×6，每個跳躍子矩陣 4×6，共用晚後跳 C 一列。子矩陣取相同起始樣本，只限制八神可選動作。','',
    '大門六欄依序為頭上揮擊、天地返、下 B、假震、抓雲投、延遲出手。每欄是嘗試輸入，可能因緩衝、遭打斷或距離形成不同動作。頭上揮擊按 ACT 209 核對，假震 ACT 129 另計。實戰分流的觀察與特殊煞車另用整局重打驗收。','',
    '|情境|樣本|八神納許策略|最壞期望淨 HP|','|---|---:|---|---:|']
    names=dict(jab='下 A',guard='蹲防',read='守轉跳 C',backC='後跳晚 C',smartC='後跳看動作出 C',upLate='原地晚 C',lateD='後跳晚 D')
    for k,g in matrix['games'].items():
        actions=matrix['hop_actions' if k.startswith('hop_') else 'actions']
        mix='、'.join(f'{names.get(a,a)} {w:.1%}' for a,w in zip(actions,g['p']) if w>1e-7)
        label=('擋跳 D' if 'jd' in k else '前走轉蹲')+('近' if 'close' in k else '外')+('・限跳' if k.startswith('hop') else '・完整')
        text.append(f"|{label}|{g['points']}|{mix}|{g['value']:.3f}|")
    text+=['',f"雙方線性規劃的最大對偶差 {verify['duality']:.3g}。重新從存檔獨立驗算 {verify['verified']:,} 筆，差異 {verify['discrepancies']} 筆。限跳子賽局的保底為負，錯判訊號仍會吃虧。", '',
        '[收益矩陣與八神配比](policies.csv) ｜ [雙方解與輸入雜湊](policies.json) ｜ [基礎分岔](actions.csv) ｜ [出手時機分岔](late.csv) ｜ [驗算](audit_matrix.json)','',
        '## 貝氏更新有沒有改變出手','',
        '按局、距離、訊號和子賽局分開計數。只讀當幀雙方狀態和八神自己的候選鍵。選招後觀察大門 ACT，最多 18 幀，無法辨識的事件不更新。每次有效觀測將舊計數乘 0.85 再加本次類別，各欄先驗 0.5。依後驗求最佳回應，與納許策略混合。適應比重為 0.45 × N/(N+4)，每一欄相對納許的預測損失最多 1.5 HP。每局重新初始化。','',
        '|組別|抽選|有效觀測|分布改變|同一亂數實際改選|最高混合比重|最大單欄預測損失|','|---|---:|---:|---:|---:|---:|---:|']
    for k,z in zip(['同開局重打','新開局錄影'],[p,s]):
        text.append(f"|{k}|{z['corner']}|{z['seen']}|{z['changed']}|{z['flips']}|{z['max_w']:.2%}|{z['max_r']:.3f} HP|")
    text+=['','同開局第 8 局 F2096，假震後驗 55.14%，適應比重 17.61%。同一抽樣值 0.38278 原會選原地晚 C，混合後選後跳看動作出 C，該幀實送右上。這是單次抽選的反事實核對，無法單獨歸因整場勝負。','',
        '[同開局逐次抽選](finalpairs/posterior.csv) ｜ [同開局版邊事件](finalpairs/wall.csv) ｜ [新局逐次抽選](show10/posterior.csv) ｜ [新局版邊事件](show10/wall.csv) ｜ [驗證腳本](verify.py)']
    from chapters import stamp,times
    ts=times(SHOW/'Iori-Corner-v2-vs-Daimon-10.mp4')
    wall=rows(SHOW/'wall.csv')
    posterior=rows(SHOW/'posterior.csv')
    head=rows(SHOW/'heads.csv')
    text+=['','## 錄影定位','',
        '下表的片中時間從第一格開始。抽選與觸發間可能隔 1 到 3 幀，表中時間取觸發點。若未觸發版邊防摔，該局仍有其他中立與防摔判斷。','',
        '|局|影片時間|觸發幀|版邊對策|後 30 幀大門／八神損血|同亂數改選|','|---:|---:|---:|---|---:|---|']
    for r in wall:
        n=int(r['round'])
        fr=int(r['origin'])
        mark=ts[sg[n-1]['video_first']+fr-2]
        a=next((z for z in posterior if z['round']==r['round'] and z['origin']==r['origin']),None)
        switch='是' if a and a['changed_draw']=='1' else '否' if a else '直接防守'
        text.append(f"|{n}|{stamp(mark)}|F{fr}|{names.get(r['selected'],r['selected'])}|{r['dealt30']}／{r['taken30']}|{switch}|")
    text+=['','### 新十場所有頭上揮擊扣血','',
        '取 ACT 209 且八神 HP 下降的影格。相鄰追擊分開記錄。最近分支只表示 30 幀內有該訊號，未必是受傷原因。','',
        '|局|片中時間|幀|八神 X|受擊前 Y|損血|最近的防摔訊號|','|---:|---:|---:|---:|---:|---:|---|']
    for r in head:
        t=ts[int(r['video_frame'])-1]
        key=r['last_rule']
        rule={'jab_block':'下 B 被防原地跳','evade':'擋跳 D 後跳','step_down':'前走轉蹲後跳','':'無'}.get(key,key)
        text.append(f"|{r['round']}|{stamp(t)}|F{r['frame']}|{r['x']}|{r['previous_y']}|{r['hp_loss']}|{rule}|")
    text+=['','## 範圍與風險','',
        '新十場有兩次版邊選招後被抓，都是外距離選下 A。第 6 局 F1530 觸發，F1541 被天地返抓到（03:34.717）。第 9 局 F2141 觸發，F2152 被天地返抓到（06:24.217）。兩次八神都已進入下 A 的 ACT 88，大門未掉血，抓取時距離分別為 67、62。手短時需要重新評估下 A 的有效距離。',
        '', '第 10 局 F789（X 736）由下 B 被防的舊分支送原地跳，F800 被頭上揮擊打中（06:53.754）。另有第 1、3、10 局共三次擋跳 D 後在版邊判斷範圍外起跳被打。新版只修兩個版邊訊號，尚無整體勝率提升的證據。','',
        f"新十場的有效觀測及未分類事件分布為 {s['labels']}。假震是以可見 ACT 129 作為分類代號，不能推知大門原本想出哪一招。對手當前按鍵沒有送給八神。每局重置統計，出現次數少的情境主要仍靠納許配比。",
        '',f"同開局八神被跳 D 打掉的總血量由 {old['jd_loss']} 增為 {p['jd_loss']} HP，投技受創期間總失血由 {old['throw_loss']} 變為 {p['throw_loss']} HP。新十場各為 {s['jd_loss']}、{s['throw_loss']} HP。完整對局在首個動作差異後會分岔，無法把所有後續變化單獨歸因於某次防守。"]
    (ROOT/'summary.md').write_text('\n'.join(text)+'\n',encoding='utf8')
if __name__=='__main__':report()
