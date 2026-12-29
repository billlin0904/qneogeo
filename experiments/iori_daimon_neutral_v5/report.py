"""Build a reproducible Traditional Chinese report from verified outcomes."""
from verify import *
from collections import Counter
def summ(x):
    return sum((Counter(z[x]) for z in games),Counter())
def pct(a):
    return ' / '.join(f'{100*v:.1f}%' for v in a)
def stamp(t):
    return f'{int(t//60):02}:{int(t%60):02}'
def score(h):
    return f'{h[0]} 比 {h[1]}'
def count(t):
    return f"{t.get('choices',0)} / {t.get('updates',0)}"
def prior(r):
    return max(longest(list(g))[0] for _,g in it.groupby(r,lambda z:z['round']))
games=[ref.read(ROOT/f'audit/show10-{n:02}.json') for n in range(1,11)]
av=ref.read(ROOT/'audit/media.json')
show=ref.read(SHOW/'results.json')
old=load(INC/'frames.csv')
new=load(SHOW/'frames.csv')
assert len(new)==sum(q['frames'] for q in games)
assert not {x['state'] for x in ref.read(SHOW/'schedule.json')} & {x['state'] for d in [INC,INC.parent/'show10'] for x in ref.read(d/'schedule.json')}
assert ref.sha(SHOW/'frames.csv')==av['trace']
d,i=summ('daimon'),summ('iori')
slow=max(games,key=lambda g:g['still'][0])
w=sum(x['result']=='L' for x in show)
l=sum(x['result']=='W' for x in show)
ko=sum(g['ko'] for g in games)
flags=[g['n'] for g in games if g['still'][0]>=180]
with (ROOT/'audit/decisions.csv').open('w',encoding='utf-8-sig',newline='') as stream:
    fields='game frame role context weight prior_draw selected act_frame'.split()
    writer=csv.DictWriter(stream,fieldnames=fields)
    writer.writeheader()
    for game in games:
        for p in sorted(game['picks'],key=lambda z:z['frame']):
            writer.writerow(dict(game=game['n'],**p))
a=[]
line=a.append
line('# 大門對八神 v5｜遠距離僵局修正與十場實戰\n')
line(f'**大門 {w} 勝，八神 {l} 勝，平手 {10-l-w} 場**。{ko} 場 KO，{10-ko} 場時間到。')
line(f'\n[完整錄影](show10/Daimon-vs-Iori-Guard.mp4)　[逐幀按鍵](show10/frames.csv)　[十場開局與種子](show10/schedule.json)　[版本指紋](show10/source.json)　[視聽檢核](audit/media.json)\n')
line('## 原存檔重現與分岔\n')
line('原局 F1756 八神造成最後一次傷害。F1786 起大門 X166、八神 X32，間距 134，血量 50 比 94。八神遠距離仍反覆送拆投 C，大門把可動防禦姿勢當成防禦鎖定，後面 497 次選擇只剩站防與蹲防。')
line('\n![原版與同狀態分岔的雙方距離及血量](comparison.png)\n')
line('\n下表為同一個開局及相同兩個控制器種子。三個分岔先由原策略重現前 1,786 幀，逐欄相符後開啟指定修正。兩邊後續各自重新決策。\n')
line('| 條件 | 最終 HP（大門／八神） | 局長（幀） | 遠距離最長靜止（幀） | F1786 後首次扣血 |')
line('|---|---|---:|---:|---|')
for k,name in [(None,'原版'),('onlyD01','只改大門'),('onlyI01','只改八神'),('fork01','同狀態雙方修正'),('full01','全程使用雙方修正')]:
    r=load(ROOT/k/'frames.csv') if k else old
    if k and k!='full01':assert r[:1786]==old[:1786]
    hit=next((v for v in r[1786:] if v['dealt']+v['taken']),None)
    first='無' if not hit else f"F{hit['frame']} {'大門' if hit['dealt'] else '八神'} −{hit['taken']+hit['dealt']}"
    end=r[-1]
    link=k if k else '../iori_daimon_corner_v4/'+INC.name
    line(f"| [{name}]({link}/frames.csv) | {end['daimon_hp']} / {end['iori_hp']} | {len(r)} | {longest(r)[0]} | {first} |")
line('\n同狀態分岔中，F1788 八神取消遠距離拆投，F1799 大門選前 AB，F1804 實際起滾。F1836 八神近 C 抓滾後收招，打掉大門 9 HP，這次前滾有代價。F1880 大門依已觀察到的近 C 調整，沿用同一個抽樣亂數，選擇從前 AB 改成跳 D，F1902 打掉八神 13 HP。分岔最後大門剩 12 HP。這只證實能恢復交手，無法把整場勝負歸功於單一改選。')
line('\n## 兩邊怎麼改\n')
line('- 八神只攔截原視覺防摔分類器的遠距離拆投請求。距離至少 96、角色與動作符合條件時，改用站防或蹲防分數較高者。近身拆投、一般重拳、已接管的版邊防摔與連段保留。')
line('- 大門保留原有 PPO 與真實防禦硬直鎖。新分支以可動 routine、停頓、接觸旗標、雙方動作、距離與位移判斷是否可以重新出招，不直接解除所有防守。')
line('- 雙方只讀已結算的狀態。雙方地面距離至少 96、位移合計不超過 11，落後方等 13 幀，其餘等 18 幀。最後 10 秒落後縮至 7 幀。兩次破局選招至少相隔 42 幀，近身和受創交回舊控制器。')
line('- 修改在獨立對戰入口生效。未覆蓋八神 v4、大門 v2.1 或各自的 PPO 權重，沒有重新訓練。')
line('\n## 重新估算破局賽局\n')
line('以過去四批紀錄取 91 個雙方可動存檔，排除本次原局與十場新開局。每個局面跑 5 × 5 個組合，總計 2,275 條 FBNeo 分岔。雙方純防守對照仍有殘留動作或傷害的 4 點整組排除，最後 87 個局面、2,175 條有效。按鍵試跑中，方向加 AB 會出遠 A，正式表改為放開方向再按 AB。')
line('\n計分取 90 幀內或回合結束前的大門淨傷害優勢，加上距離縮短量除以 80 並限制在 ±1。一般權重 1，大門追分 3，八神追分 −1。落後且剩 10 秒內或已靜止至少 55 幀，追分方移除純防守。這是短窗局部收益，沒有重算完整終局勝率或既有起身表。每個格子測的是按鍵方案，對手可以中斷招式。動作結束後用守勢補足估分窗口，實戰則交回各自的控制器。')
line('\n[各距離收益矩陣與雙邊納許解](equilibria.json)　[局面索引](fixtures/index.json)　[分岔 1](final0.csv)　[分岔 2](final1.csv)　[分岔 3](final2.csv)　[分岔 4](final3.csv)\n')
line('下表列一般局面。大門依序為防守、步進站 D、跳 D、前 AB、短衝煞車。八神依序為防守、站 C、重闇拂、跳 C、步進下 B。\n')
line('| 距離 | 存檔數 | 大門納許比例 | 八神納許比例 | 大門均衡收益 |')
line('|---|---:|---|---|---:|')
for k,name in enumerate(['96–119','120–150','151 以上']):
    tab=TABLES[str(k)+'-base']
    line(f"| {name} | {tab['n']} | {pct(tab['p'])} | {pct(tab['q'])} | {tab['v']:.3f} |")
line(f"\n三距離乘三情境共九張表，原始與對偶線性規劃最大差 {max(z['gap'] for z in TABLES.values()):.2g}。最遠一組取樣上限 205，超出仍沿用該組。")
line('\n雙方各自記錄本局對手的反應，跨距離共用本局計數。每次可辨識觀測折扣 0.85，先驗每類 0.5。反應由已發生的動作及位移推定，辨識不出就跳過。對合法反應重新正規化，λ 取 0.45 × n/(n+4) 與 1.5/最大單欄損失的較小值。單欄限額的單位是本表收益分。\n')
line('| 玩家 | 破局選招 | 有效貝氏更新 | 機率有變 | 同亂數實際改選 | 追分表選招 |')
line('|---|---:|---:|---:|---:|---:|')
for role,z in [('大門',d),('八神',i)]:line(f"| {role} | {z['choices']} | {z['updates']} | {z['shift']} | {z['resample']} | {z['urgent']} |")
line('\n[逐次破局選招](audit/decisions.csv)以同一亂數比較純納許與實戰分布，未將只改機率算成實際改選。每局的 daimon.jsonl 和 iori.jsonl 記錄先驗、後驗、λ、實際抽樣與觀測。這裡只計新分支，其他中立及版邊決策另記。act_frame 為選招後 48 幀內第一個符合的動作，僅作實際出招的輔助核對，不能證明因果。')
line('\n## 十場實戰與錄影索引\n')
line('遠距離靜止定義為距離至少 96、雙方 X 及 HP 完全不變。用 180 幀作診斷警示。這個指標能抓到原局的停滯，不能排除雙方有移動但無效的重複攻防。\n')
wave=[x['act_frame'] for x in games[6]['picks'] if x['selected']=='waveC']
assert wave==[2104,2191]
line(f"**可先看 {stamp(av['starts'][6]+(wave[0]-1)/59.18-1)} 附近。** 第七場八神剩 18 HP、大門剩 23 HP，八神 F2104、F2191 兩次出重闇拂，第一發削 1 HP，之後跳 C 及近身連段取勝。這兩次抽樣在純納許和貝氏調整後都會選重闇拂。\n")
eighth=next(z for z in games[7]['picks'] if z['frame']==1699)
assert (eighth['prior_draw'],eighth['selected'],eighth['act_frame'])==('cover','waveC',1710)
line(f"**第八場 {stamp(av['starts'][7]+1698/59.18-1)} 附近有實際改選。** 八神 F1699 原抽樣為守距，後驗混合權重 {eighth['weight']:.1%} 後改選重闇拂，F1710 發動。大門 F1739 跳 D 打掉八神 10 HP，F1808 雙方剩 2 比 1，F1930 大門再以跳 D 收尾。這次有改選，但不能由此推斷改選能提高勝率。\n")
line('| 局 | 片中時間 | 大門／八神 HP | 結果 | 最長靜止幀 | 大門選招／更新 | 八神選招／更新 |')
line('|---:|---|---|---|---:|---|---|')
for z,start in zip(games,av['starts']):
    n=z['n']
    h=z['hp']
    end=('大門勝' if h[0]>h[1] else '八神勝' if h[1]>h[0] else '平手')+(' KO' if z['ko'] else ' 時間到')
    line(f"| [{n}](audit/show10-{n:02}.json) | {stamp(start)} | {score(h)} | {end} | {z['still'][0]} | {count(z['daimon'])} | {count(z['iori'])} |")
line(f"\n最長為第 {slow['n']} 場 F{slow['still'][1]} 起 {slow['still'][0]} 幀（{slow['still'][0]/59.18:.2f} 秒），達到警示門檻的場次為 {flags or '零'}。十場未與舊版逐一配對，戰績只作展示。")
line(f"\n破局表內大門選前 AB 共 {d['roll']} 次，48 幀內看到 ACT 51 共 {d['act_roll']} 次。八神選重闇拂 {i['waveC']} 次，同一窗口看到 ACT 154 共 {i['act_waveC']} 次。第三場 F4265 選重闇拂時只剩 4 幀，尚未完成輸入便時間到，沒有算成發招。")
line(f"\n從各局初始存檔逐幀重播，核對 {len(new):,} 幀的雙方血量、水平位置、動作、氣珠與計時器。錄影含結算共 {av['frames']:,} 幀，1326 × 776，{av['duration']:.2f} 秒，AAC 雙聲道。全片解碼通過，影音長度差 {abs(av['duration']-av['duration_audio']):.3f} 秒。")
line('\n[雙方選招](space_game.py) · [動作輸入](actions.py) · [大門與實況](live5.py) · [八神](p2.py) · [矩陣](matrix.py) · [測試](tests.log) · [逐幀驗證](verify.py)')
line('\n## 另查神樂千鶴 v0.3+R\n')
ch=ROOT.parents[1]/'training/chizuru/runs/aes-v03r-20261227-195515-785287'
with (ch/'frames.csv').open(encoding='utf-8-sig') as fp:
    cr=[{k:int(z[k]) for k in ('frame','round','gap','hp','opp_hp')} for z in csv.DictReader(fp)
        if int(z['round_frame'])>0 and int(z['round']) and min(int(z['hp']),int(z['opp_hp']))>0 and z['gap']!='']
clen=[same_gap([dict(gap=z['gap'],daimon_hp=z['hp'],iori_hp=z['opp_hp'],frame=z['frame']) for z in group]) for k,group in it.groupby(cr,lambda z:z['round'])]
assert len(clen)==11
line(f'回查神樂舊片 11 局，以遠距離血量和間距不動作比較（神樂逐幀表未含雙方 X），最長 {max(clen)} 幀，對東丈的最後三局最長 {max(clen[-3:])} 幀。前四關全勝，第五關 1 比 2 敗給東丈。前 A 接成第二擊共 6 次。五次連膝投分岔連按 C 的合計傷害由 85 降至 20，尚未整合進神樂實戰版。神樂沒有參與本次十場或矩陣訓練。')
line('\n[神樂原片與時間碼](../../training/chizuru/runs/aes-v03r-20261227-195515-785287/highlights.md) · [對東丈分岔結果](../../training/chizuru/runs/aes-v03r-20261227-195515-785287/joe-audit/summary.md)')
(ROOT/'summary.md').write_text('\n'.join(a)+'\n',encoding='utf8')
print(a[1],a[-4],a[-3])
