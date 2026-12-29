"""Report only complete rounds with verified deterministic replays."""
from lab import HERE,ref
from collections import Counter
from itertools import groupby
import csv
def get(folder):
    r=ref.read(folder/'results.json')
    v=ref.read(folder/'verified.json')
    assert len(r)==10 and v['trace']==ref.sha(folder/'frames.csv')
    games={n:list(rows) for n,rows in groupby(ref.rows(folder/'frames.csv'),lambda x:int(x['round']))}
    tot=Counter()
    for k in 'frames jd_guard jd_loss throw tenchi throw_loss evade ground'.split():tot[k]=sum(s.get(k,0) for s in r)
    tot.update(s['result'] for s in r)
    tot['perfect']=sum(s['daimon']==104 and s['iori']==0 for s in r)
    tot['dealt']=sum(104-s['daimon'] for s in r)
    tot['taken']=sum(104-s['iori'] for s in r)
    return games,r,v,tot
names={'evade':'擋跳 D 後近身前走','ukemi':'超受身貼近','jab_block':'下 B 碰到防禦姿勢','step_down':'前走轉蹲','rush_grab':'突進抓起手'}
def report():
    root=HERE/'duel03'
    a,rs,av,t0=get(HERE/'duel02')
    b,ss,bv,t1=get(root)
    assert av['hashes']==bv['hashes']
    assert [r['state'] for r in av['games']]==[r['state'] for r in bv['games']]
    assert all(x[j]==y[j] for x,y in zip(rs,ss) for j in ('game','lag','iori_seed','daimon_seed'))
    branch=[]
    steals=[]
    for n,game in b.items():
        for j,r in enumerate(game):
            if r['rule'] in names:
                trail=game[j:j+45]
                branch.append([n,j+1,r['rule'],r['before_gap'],len(trail),
                    int(any(x['iori_act']=='122' for x in trail)),
                    int(any(x['iori_act']=='122' and int(x['dealt'])>0 for x in trail)),
                    int(any(int(x['grabbed']) for x in trail)),
                    sum(int(x['dealt']) for x in trail),sum(int(x['taken']) for x in trail)])
            if int(r['grabbed']):
                hist=game[max(0,j-15):j]
                steals.append([n,j+1,r['daimon_act'],r['iori_act'],r['before_gap'],r['daimon_action'],
                    ','.join(k for k,_ in groupby(o['daimon_act'] for o in hist)),
                    ','.join(k for k,_ in groupby(o['iori_act'] for o in hist))])
    def save(name,keys,rows):
        with (root/name).open('x',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(keys.split());w.writerows(rows)
    save('escapes.csv','game frame rule gap window jump_c c_damage caught dealt taken',branch)
    save('grabs.csv','game frame daimon_act iori_act pre_gap daimon_option last_15_da last_15_io',steals)
    save('paired.csv','game lag daimon_seed iori_seed initial_iori initial_daimon iori daimon initial_throws throws initial_tenchi tenchi outcome',
        ([s['game'],s['lag'],s['daimon_seed'],s['iori_seed'],r['iori'],r['daimon'],s['iori'],s['daimon'],r['throw'],s['throw'],r['tenchi'],s['tenchi'],s['result']] for r,s in zip(rs,ss)))
    metric=[('八神勝','W'),('平手','D'),('大門勝','L'),('大門滿血獲勝','perfect'),('被投技抓到','throw'),('其中天地返','tenchi'),
            ('被投動作中損血','throw_loss'),('擋住跳 D','jd_guard'),('大門跳 D 動作中損血','jd_loss'),('八神總輸出','dealt'),('八神總損血','taken'),('模擬幀數','frames')]
    def join(seq):return '\n'.join(seq)
    overall=join(f'|{label}|{t0[k]}|{t1[k]}|' for label,k in metric)
    counts=Counter(x[2] for x in steals)
    detail=join(f"|{s['game']}|{s['iori']}：{s['daimon']}|{s['result']}|{s['throw']}|{s['tenchi']}|{s['jd_guard']}|{s['frames']}|" for s in ss)
    bycue=[]
    for k,explain in names.items():
        batch=[r for r in branch if r[2]==k]
        bycue.append(f'|{explain}|{len(batch)}|{sum(r[5] for r in batch)}|{sum(r[6] for r in batch)}|{sum(r[7] for r in batch)}|')
    grabinfo=join(f'|{r[0]}|F{r[1]}|{r[2]}|{r[3]}|{r[4]}|{r[5]}|' for r in steals)
    with (root/'summary.md').open('x',encoding='utf8') as f:
        f.write(f"""# 八神對大門 v2.1｜防摔修正與十局實戰

新版八神 **{t1['W']} 勝、{t1['L']} 敗、{t1['D']} 和**。同一批開局的兩個版本分別被抓 {t0['throw']}、{t1['throw']} 次，少 {t0['throw']-t1['throw']} 次（{1-t1['throw']/t0['throw']:.1%}）。天地返從 {t0['tenchi']} 次降到 {t1['tenchi']} 次。這十局用於修補及回歸，不能外推新開局勝率。

## 兩次皆由雙方重新選招

|指標|只補跳 D 防後避投|再補地面防摔|
|---|---:|---:|
{overall}

P1 大門 v2.1，專屬遠距 27-0。P2 八神使用原本 Ordinary v3、RollCRuntime、Stage3 bc05548、Global v1.4 與 C_v4，外加獨立的逐幀防摔決策。沿用本機 PyTorch 權重，每局重設控制器。僅大門與八神對局啟用。雙方都看送鍵前狀態，八神沒有取得大門本幀按鍵或選招資訊。這是兩個 AI 互打，Level 8 家用版開局由模型接管兩側。

|局|八神：大門 HP|八神結果|被摔|其中天地返|跳 D 格擋|幀數|
|---:|---|---|---:|---:|---:|---:|
{detail}

[逐局配對](paired.csv) · [完整逐幀](frames.csv) · [第一批對照](../duel02/frames.csv) · [重播驗證](verified.json)

## 防摔何時出手

原版先用 10 份舊重播核對。觀察大門出跳 D（ACT 123）時，八神能動且原本要蹲防，距離 ≤105 才改站防。確認實際防住後，第一個可動幀若大門正前走、落地且距離 ≤86，後小跳 C。五例的前走發生在蹲下前一幀。其他四例在第二次跳 D 後出現相同訊號。首傷原幀後 85 幀內，十局合計損血從 249 降為只站防的 59，再降至 0，反打 38 HP。[原始分岔](../verification.csv)

第一批完整對戰仍被天地返反抓，追加地面預判。以 51 個訊號點做固定對手輸入的 62 幀內分岔，檢查後跳、原地跳、前跳。下 B 收招必須等八神可動才跳，太早按上會被收招吃掉。超受身貼近採前小跳 C，前走轉蹲採後小跳 C，下 B 後對手仍有防守跡象時採原地小跳 C。另對突進抓加入後跳候選。後者沒有獨立分岔樣本。所有預判都有可能被打擊反制。[時機與方向](../ready.csv)

|判斷依據|發動|45 幀內出跳 C|跳 C 期間對手扣血|45 幀內被抓|
|---|---:|---:|---:|---:|
{join(bycue)}

統計視窗從發動幀起最長 45 幀，回合結束即停止。視窗可能重疊。出現預警不保證對手真的打算抓人，不能當成成功躲投次數。[預警明細](escapes.csv)

## 剩餘被抓事件

|局|幀|大門 ACT|八神 ACT|前一幀距離|大門選項|
|---:|---:|---:|---:|---:|---|
{grabinfo}

以八神首次進入 400–499 動作區間計一次，ACT 155 另計天地返。空中追投及倒地追加單獨保留在[被投前 15 幀紀錄](grabs.csv)，不能把它們都視為地面可跳的空檔。

## 驗證範圍

兩批都使用開局 120–129，逐局比對存檔 SHA-256 和雙方種子。FBNeo 實際以錄下的按鍵重播，共 {av['verified_frames']+bv['verified_frames']:,} 幀，逐幀核對兩邊角色 ACT、血量、X、格擋與投技進入，以及八神原提案經防摔層後的送鍵。對照和修正版存檔均留在各批目錄。舊角色權重與預設入口未更動。本次只有逐幀資料和可重播存檔，沒有錄製影片。
""")
    print(t0,t1,counts,bycue)
if __name__=='__main__':report()
