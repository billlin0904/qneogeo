"""Verify the ten rounds and inspect real ACT 159 contacts from the live RAM trace."""
from pathlib import Path
import csv,sys,collections,itertools
def contacts(path):
    with (path/'frames.csv').open(encoding='utf8') as f:records=list(csv.DictReader(f))
    out=[]
    for g,group in itertools.groupby(records,key=lambda u:int(u['round'])):
        start=0;first=False
        prev=None
        for z in group:
            assert z['omega_ex']=='1' and z['cpu_external_pad']=='0'
            if prev is not None and int(prev['omega_act'])==159:
                if not start:start=int(prev['frame']);first=False
                age=int(z['frame'])-start
                before,now=int(prev['daimon_stop']),int(z['daimon_stop'])
                if 0<now<128 and (before>=128 or now>before):
                    flag=int(z['daimon_contact'])
                    res='block' if flag==32 and 26<=int(z['daimon_act'])<=38 else 'hurt' if flag==96 else 'other'
                    if age==7:first=res=='block'
                    out.append(dict(round=g,start=start,frame=int(z['frame']),video_frame=int(z['video_frame']),
                                    age=age,first_block=first,result=res,loss=int(prev['daimon_hp'])-int(z['daimon_hp']),
                                    stance=z['action'],pad=z['daimon_pad']))
            else:start=0
            prev=z
    return out
if __name__=='__main__':
    path19=Path(__file__).resolve().parent/sys.argv[1]
    hits19=contacts(path19)
    sec19=[z for z in hits19 if z['age']==37]
    good19=[z for z in sec19 if z['first_block']]
    print('ACT159',collections.Counter((z['age'],z['result']) for z in hits19),'2nd after guard',len(good19))
    if '--live' in sys.argv:sys.exit()
    template=Path(__file__).with_name('clark19_review.py').read_text(encoding='utf-8')
    for a,b in [('clark19-','omega19-'),('vs-Clark','vs-Omega-Rugal'),('克拉克','Ω 路卡爾'),('clark','omega'),
                ('Clark series','Omega Rugal series'),('11-0','36-1'),('起跳第 4 幀 D','第二腳格擋'),
                ("d4=events['omega_jd_D4']","second_block=sum(z['round']==i and z['result']=='block' for z in sec19)"),
                ("'d4'","'second_block'"),('遠距判斷、早 D 和防禦欄','遠距判斷和防禦修正欄')]:
        template=template.replace(a,b)
    exec(compile(template,'recording_review','exec'))
    with (path19/'omega_contacts.csv').open('w',newline='',encoding='utf-8-sig') as fp:
        w=csv.DictWriter(fp,fieldnames='round start frame video_frame age first_block result loss stance pad'.split())
        w.writeheader();w.writerows(hits19)
    with (path19/'summary.md').open('a',encoding='utf-8') as fp:
        fp.write('\n## ACT 159 連踢\n\n')
        for title,cases in [('第二腳實際接觸',sec19),('其中第一腳已擋住',good19)]:
            counts=collections.Counter(z['result'] for z in cases)
            fp.write(f"- {title} {len(cases)} 次，擋住 {counts['block']} 次，受創 {counts['hurt']} 次，其他 {counts['other']} 次。\n")
        fp.write('\n沿用 v1.8 回歸定義，動作開始後 +7 幀為第一腳，+37 幀為第二腳，按停頓起點、大門動作碼及受創／格擋旗標核對。[逐次接觸表](omega_contacts.csv)\n')
