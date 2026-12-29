"""Retrospective, one view per actual round. No game inputs or end state in live scoring."""
from pathlib import Path
import json
import csv
from collections import deque
from itertools import groupby

# Only decode character/ACT pairs checked in the local replays.  A policy
# label alone can outlive the animation or describe a blocked/cancelled route.
MOVES={
    '大門':{80:'下 A',123:'跳 D',128:'地雷震',139:'抓雲投',142:'切株返',
            155:'天地返',189:'超大外割',209:'頭上揮擊'},
    '八神':{97:'下 B',98:'近 C',99:'遠 C',88:'下 A',122:'跳 C',142:'葵花一段',
            146:'葵花二段',150:'葵花三段',179:'前 A',183:'百合折'},
    '神樂':{98:'近 C',99:'遠 C',106:'下 C',169:'玉響',212:'前 A'},
    '東丈':{170:'突進踢'},
}


def seconds(value):
    if not value:
        return None
    m,s=value.split(':')
    return 60*int(m)+float(s)


def attack(p,side,names):
    name=names[0 if side==1 else 1]
    act=p.act if side==1 else p.other
    return MOVES.get(name,{}).get(act, f'ACT {act}')


def lead(p):
    return (p.hp>p.foe)-(p.hp<p.foe)


def swing(seq,sign,window):
    """Largest move of the recorded estimate toward the winner. No terminal 0/100."""
    q=deque()
    best=(0.,0,0)
    for k,p in enumerate(seq):
        x=p.raw*sign
        while q and p.f-seq[q[0]].f>window:
            q.popleft()
        while q and x<=seq[q[-1]].raw*sign:
            q.pop()
        q.append(k)
        delta=(x-sign*seq[q[0]].raw)*100
        if delta>best[0]:
            best=(delta,q[0],k)
    return best


def analyse(seq,names,window=180,blocks=()):
    if not seq or not seq[-1].terminal or not lead(seq[-1]):
        return None
    if any(a.game!=b.game or a.role!=b.role or a.f+1!=b.f for a,b in zip(seq,seq[1:])):
        raise ValueError('Expected a single contiguous round')
    winner=lead(seq[-1])
    who=lambda sign:names[int(sign<0)]
    # Ties neither create a new leader nor erase the preceding one.
    changes=[]
    prev=0
    for k,p in enumerate(seq):
        sign=lead(p)
        if sign:
            if prev and sign!=prev:
                changes.append(k)
            prev=sign
    changes_hp=[k for k in range(1,len(seq)) if
                (seq[k].hp,seq[k].foe)!=(seq[k-1].hp,seq[k-1].foe)]
    gap=lambda p:winner*(p.hp-p.foe)
    worst=min(range(len(seq)),key=lambda k:gap(seq[k]))
    pivot=changes[-1] if changes else None
    origin=worst if pivot is not None else 0
    # Do not credit an opening combo that was completely undone before the comeback.
    diff,s,e=swing(seq[origin:],winner,window)
    s+=origin
    e+=origin
    end=len(seq)-1
    def info(k):
        p=seq[k]
        return dict(f=p.f,v=p.video,tc=p.time,sec=seconds(p.time),
                    rate=round(100*p.raw,3),hp=[p.hp,p.foe])
    def segment(tag,start,mark,last,sign):
        moves=[]
        for k in changes_hp:
            if start<k<=last and sign*lead_change(seq[k-1],seq[k])>0:
                moves.append(attack(seq[k],sign,names))
        before=info(start)
        after=info(last)
        return dict(tag=tag,side=who(sign),before=before,mark=info(mark),after=after,
                    cue=info(max(0,start-59)),stop=info(min(end,last+60)),
                    route=' → '.join(item for item,_ in groupby(moves)) or '見逐幀紀錄')
    def exchange(k,tag,sign=None):
        # Include preceding damage in the same burst; do not call it a true combo.
        if sign is None:
            sign=lead(seq[k])
        strikes=[j for j in changes_hp if j<=k]
        first=k
        for j in reversed(strikes[:-1]):
            if first-j>105 or seq[k].f-seq[j-1].f>window or sign*lead_change(seq[j-1],seq[j])<=0:
                break
            first=j
        last=k
        for j in changes_hp:
            if j<=k:
                continue
            if j-last>105 or seq[j].f-seq[first-1].f>window or sign*lead_change(seq[j-1],seq[j])<=0:
                break
            last=j
        return segment(tag,first-1,k,last,sign)
    turns=[exchange(k,'短暫反超' if k!=pivot else '最後反超') for k in changes]
    pressure=segment('最大回升' if winner>0 else '最大下滑',s,e,e,winner)
    key=turns[-1] if turns else pressure
    finish='KO' if not min(seq[-1].hp,seq[-1].foe) else '時間到'
    close=changes_hp[-1] if changes_hp else end
    if changes_hp:
        sign=1 if lead_change(seq[close-1],seq[close])>0 else -1
        final=exchange(close,'最後反撲' if sign!=winner else 'KO' if finish=='KO' else '最後得分',sign)
    else:
        final=segment(finish,max(0,end-1),end,end,winner)
    # A comeback can span many exchanges and long stretches without damage.
    # Retain the last visit to the deepest deficit, not an earlier false start.
    arc=None
    if pivot is not None:
        bottom=max(k for k in range(pivot) if gap(seq[k])==gap(seq[worst]))
        first=bottom+1
        start=max(0,first-149)
        for j in reversed(changes_hp):
            if start<j<=bottom:
                start=j
                break
        arc=segment('完整逆轉',start,first,end,winner)
        arc['cue']=info(start)
        arc['route']=attack(seq[first],winner,names)+' 起勢 → '+attack(seq[pivot],winner,names)+' 反超'
        arc['steps']=[dict(info(start),label='谷底'),dict(info(first),label='反攻'),
                      dict(info(pivot),label='反超'),dict(info(end),label=finish)]
        arc['beats']=[dict(info(j),label=attack(seq[j],1 if lead_change(seq[j-1],seq[j])>0 else -1,names))
                      for j in changes_hp if start<j<=end]
        arc['mark']=info(start)
    losses=[]
    followups=[]
    for ix,block in enumerate(blocks):
        i=block['frame']-seq[0].f
        if not 0<=i<len(seq) or seq[i].video!=block['video']:
            raise ValueError('Guard log does not match the selected footage')
        # Only the next uncontested damage within 75f. Filter chip, trades,
        # and earlier exchanges interrupted by another block or our own hit.
        until=min(end,i+75)
        if ix+1<len(blocks):
            until=min(until,blocks[ix+1]['frame']-seq[0].f-1)
        j=next((k for k in changes_hp if i<k<=until),None)
        if j is None or seq[j].hp>=seq[i].hp or seq[j].foe!=seq[i].foe or 26<=seq[j].act<=38:
            continue
        last=j
        for k in changes_hp:
            if k<=j:
                continue
            if k-j>60 or seq[k].foe!=seq[i].foe or 26<=seq[k].act<=38:
                break
            last=k
        d=i+block.get('decision',0)-block['video']
        choice=i<d<=j
        ev=segment('被擋後失血',i,d if choice else j,last,1)
        ev['route']=attack(seq[i],1,names)+'被擋'
        ev['steps']=[dict(info(i),label='被擋')]
        if choice:
            move='站 C' if block['action']=='poke' else {'block_high':'站防','block_low':'蹲防'}.get(block['action'],'再選招')
            if move=='站 C':
                act=next((k for k in range(d,j+1) if seq[k].act in (98,99)),None)
                if act is not None:
                    move=attack(seq[act],1,names)
            ev['route']+=' → '+move
            ev['steps'].append(dict(info(d),label=move))
            ev['tests']=block.get('tests',{})
            following=next((k for k in range(d+1,j) if seq[k].action!=block['action']),None)
            if following and seq[following].action.startswith('nor_'):
                ev['route']+=' → 祝詞'
                ev['steps'].append(dict(info(following),label='祝詞'))
        ev['route']+=f" → 掉 {seq[i].hp-seq[last].hp} HP"
        ev['steps'].append(dict(info(j),label='挨打'))
        if last!=j:
            ev['steps'].append(dict(info(last),label='追擊'))
        ev['flip']=pivot is not None and j<=pivot<=last and winner==-1
        if ev['flip']:
            ev['tag']='被擋後丟掉領先'
        losses.append(ev)
        # Link a separate failed commitment only when there was no return
        # damage or another block between the two. Do not count it as a combo.
        follow=next((k for k in changes_hp if last<k<=last+180),None)
        if follow is None or seq[follow].hp>=seq[last].hp or seq[follow].foe!=seq[last].foe:
            continue
        if ix+1<len(blocks) and blocks[ix+1]['frame']<=seq[follow].f:
            continue
        if 26<=seq[follow].act<=38 or seq[follow].act!=169:
            continue
        decision=next((f for f,action in reversed(block.get('more',[]))
                       if seq[last].video<f<=seq[follow].video and action=='reflect'),None)
        if not decision:
            continue
        k=follow-(seq[follow].video-decision)
        later=segment('下一次失血',k-1,k,follow,1)
        later['route']=f"玉響 → {names[1]}{attack(seq[follow],-1,names)} → 掉 {seq[last].hp-seq[follow].hp} HP"
        later['steps']=[dict(info(k),label='選玉響')]
        branches=block.get('legacy',{})
        later['tests']=branches.get(decision,{})
        late=next((q for q in range(k+1,follow) if seq[q].video in branches and seq[q].act==169),None)
        if late is not None:
            later['steps'].append(dict(info(late),label='玉響中'))
            later['late']=dict(info(late),tests=branches[seq[late].video])
        later['steps'].append(dict(info(follow),label='挨打'))
        later['follow']=True
        ev['stop']=later['stop']
        ev['nextLoss']=dict(info(follow),hpLost=seq[last].hp-seq[follow].hp)
        followups.append(later)
    losses.sort(key=lambda x:(not x['flip'],x['before']['rate']-x['after']['rate']<10,x['mark']['f']))
    events=[e for e in losses if e['flip']]+followups+([arc] if arc else [])+[e for e in losses if not e['flip']]
    for event in turns[-1:]+[pressure,final]+turns[:-1]:
        match=next((old for old in events if 'steps' not in old and old['before']['f']==event['before']['f']
                    and old['after']['f']==event['after']['f']),None)
        if match is None:
            events.append({**event})
        else:
            match['tag']+=' · '+event['tag']
    if pivot is not None and worst>0:
        events.append(exchange(worst,'勝方落後最多',-winner))
    # Full per-frame playback timestamps and values, independent of post-round holds.
    line=[]
    for p in seq:
        value=round(100*p.raw,2)
        if not line or value!=line[-1][1] or p.f==seq[-1].f:
            line.append([p.f,value])
    start=info(0)
    result=dict(game=seq[0].game,players=names,winner=who(winner),winnerSide=winner,method=seq[0].source,
                finish=finish,start=start,end=info(end),worst=info(worst),deficit=max(0,-gap(seq[worst])),
                count=len(changes),key=key,turns=turns,swing=pressure,change=round(diff,3),final=final,
                kind='逆轉' if changes else '未曾落後',line=line,events=events,arc=arc,losses=losses,followups=followups,
                stamps=[round(seconds(p.time)*1000) for p in seq] if start['tc'] else [])
    return result


def lead_change(a,b):
    return (b.hp-b.foe)-(a.hp-a.foe)


def score(p):
    return '–'.join(map(str,p['hp']))


def when(p):
    return (p['tc']+' ' if p['tc'] else '')+f"F{p['f']}"


def publish(data,movie,out,names,window=180,blocks=None):
    out=Path(out)
    games=[]
    omit=[]
    seen=set()
    for (role,n),seq in data.items():
        if n in seen:
            continue
        seen.add(n)
        result=analyse(seq,[names[role],seq[0].opponent],window,(blocks or {}).get(n,()))
        if result is None:
            omit.append(n)
        else:
            games.append(result)
    games.sort(key=lambda g:(-g['deficit'],-g['count'],g['game']))
    link=Path(movie).resolve().as_uri() if movie else ''
    lines=['# 對戰轉折回看','',
           f'已判定勝負 {len(games)} 局，其中 {sum(bool(g["count"]) for g in games)} 局由曾經落後的一方逆轉。依勝方最大落後血量排序，每局只列一次。','',
           '[開啟逐局回看](turning_points.html) · [全部反超與結尾](turning_points.csv)','',
           '## 哪次反超之後就守住了','',
           '|局|雙方（依 HP 順序）|勝方|最多落後|換手次數|從這裡看|最後反超／未落後時的最大變化|終局 HP|',
           '|---|---|---|---:|---:|---|---|---|']
    if omit:
        lines.insert(3,'平手或未完局不選決勝點。略過局號 '+', '.join(map(str,omit))+'。')
    for g in games:
        key=g['key']
        cue=(g['arc'] or key)['cue']
        lines.append(f"|[{g['game']}](turning_points.html#{g['game']})|{' / '.join(g['players'])}|{g['winner']}|{g['deficit']} HP|{g['count']}|{when(cue)}|{key['tag']} {when(key['mark'])}|{score(g['end'])} {g['finish']}|")
    lines+=['','## 如何判讀','',
      '以實際 HP 差確認領先。第一次領先不算反超，追平後要確實超前才算。最後反超指此後直到終局都沒有再落後。沒有反超的場次只列最大變化。','',
      f'勝率取第一位角色的原始估計，排除賽後強制顯示的 0% 或 100%。從勝方最大落後時起算，取 {window} 幀內最有利於勝方的一段。動作取扣血時的 ACT，相鄰傷害間隔最多 105 幀，整段最多 {window} 幀。這是回看區間，是否為真連段或改選就能贏，仍需分岔驗證。','']
    records=[]
    lines+=['完整逆轉從勝方最後一次落後最多、開始追分前最多 149 幀播到終局。曲線保持每幀原值，標記反攻第一擊及最後反超。','']
    if blocks:
        lines+=['被擋後失血採雙方同時停頓、對方防禦動作且連擊為零。75 幀內下一次血量變化須為自己單方失血，排除防禦削血、相殺和再次格擋。後續 60 幀內同向失血一起列出。僅是回看線索，是否能防另看同狀態分岔。','']
    for g in games:
        key=g['key']
        role=g['players'][0]
        lines += [f"## 第 {g['game']} 局　{g['winner']}勝　{score(g['end'])} {g['finish']}",'',
          f"{' / '.join(g['players'])}。{role}的勝率取自"+('原紀錄的模型輸出。' if g['method']=='logged_contact' else '血差估計。'),'']
        if g['deficit']:
            lines.append(f"- **最大落後**　{when(g['worst'])}，{score(g['worst'])}，{g['winner']}落後 {g['deficit']} HP。")
        for ev in ([g['arc']] if g['arc'] else [])+g['losses']+g['followups']+g['turns']+[g['swing'],g['final']]:
            a,b,c=ev['before'],ev['mark'],ev['after']
            recap=f"{ev['tag']}　{ev['side']}　{when(b)}"
            if ev['cue']['tc'] and link:
                recap=f"[{recap}]({link}#t={ev['cue']['sec']:.3f})"
            lines.append(f"- {recap}　{ev['route']}。{score(a)} → {score(c)}，{role} {a['rate']:.1f}% → {c['rate']:.1f}%。")
            if ev.get('tests'):
                tests=ev['tests']
                lines.append('  - 同一決策幀分岔，損血量為'+'、'.join(
                    f"{title} {tests[k]['loss']} HP（{tests[k]['frames']} 幀）"
                    for k,title in [('original','原局'),('stand','站防'),('crouch','蹲防'),('roll','前 AB')] if k in tests)+'。')
            if ev.get('late') and 'stand' in ev['late']['tests']:
                late=ev['late']
                lines.append(f"  - 延到 {when(late)} 才按站防，仍損失 {late['tests']['stand']['loss']} HP。")
            records.append([g['game'],*g['players'],g['winner'],g['deficit'],g['count'],ev['tag'],ev['side'],ev['route'],
                            ev['cue']['tc'],ev['cue']['f'],b['tc'],b['f'],b['v'],a['f'],c['f'],*a['hp'],*c['hp'],a['rate'],c['rate'],g['finish']])
        lines.append('')
    with (out/'turning_points.csv').open('x',newline='',encoding='utf-8-sig') as stream:
        w=csv.writer(stream)
        w.writerow('game side1 side2 winner max_deficit lead_changes event actor route seek_time seek_frame mark_time mark_frame video_frame before_frame after_frame hp1 hp2 end_hp1 end_hp2 pct1_before pct1_after result'.split())
        w.writerows(records)
    payload=json.dumps(dict(games=games,movie=link,window=window),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    page=Path(__file__).with_name('review.html').read_text(encoding='utf8').replace('/*MATCH_DATA*/',payload)
    for file,content in [('turning_points.html',page),('turning_points.md','\n'.join(lines))]:
        with (out/file).open('x',encoding='utf-8') as f:
            f.write(content)
    return games
