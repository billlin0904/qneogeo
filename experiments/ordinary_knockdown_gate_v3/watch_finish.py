"""Update a human-readable progress sheet. No results are used to modify play."""
from pathlib import Path
import time,sys,subprocess,json,os
D=Path(__file__).resolve().parent

def all_files(key):return all((D/a/key).exists() for a in ('normal','ab'))
def ok(b):return '完成' if b else '等待中'
def status():
    info=['# 普通擊倒 v3 驗收進度','',time.strftime('%Y-%m-%d %H:%M:%S')+'　台灣時間','',
          '| 工作 | 狀態 |','|---|---|',
          '| 新 16 家族封存 | '+ok((D/'holdout.json').is_file())+' |',
          '| 228 個校準場景、兩路共 9,120 個局部分岔 | '+ok(all_files('check_branches.csv'))+' |']
    for k,name in [('dev','53 家族建表，8 種子'),('freeze','凍結兩套配比與 53 折交叉驗證'),('blind','新 16 家族盲測，8 種子'),('dynamic_normal','正常倒地，30 組變招'),('dynamic_ab','AB 受身，30 組變招'),('final','獨立驗算與總報告')]:
        if k=='freeze':text=ok((D/'frozen.json').exists())
        elif k=='final':text=ok((D/'summary.md').is_file() and (D/'audit_results.json').is_file())
        else:
            log=D/(k+'.progress')
            if not log.exists():text='等待中'
            else:
                seq=log.read_text().splitlines()
                current=seq[-1].split()
                if 'done' in current:text='完成'
                elif '/' in current:text=f'{current[1]} / {current[3]} 個工作批次（{int(current[1])/int(current[3]):.1%}）'
                else:text='計算中'
        info.append(f'| {name} | {text} |')
    info+=['','工作批次按完整交接狀態去重，矩陣僅計需重跑的狀態。動態測試另按續打種子分批。進度與通過門檻分開判斷。','',
           '[驗收規格](protocol.md) · [留出集](fresh/README.md)']
    if (D/'summary.md').exists():info.append('[最終報告](summary.md)')
    tmp=D/'status.tmp'
    tmp.write_text('\n'.join(info)+'\n',encoding='utf-8')
    os.replace(tmp,D/'status.md')
def run(name):
    with open(D/'finalize.log','a',encoding='utf-8') as f:
        subprocess.run([sys.executable,'-B',name],cwd=D,stdout=f,stderr=f,check=True)
if __name__=='__main__':
    while not all_files('stage3_gate.json'):
        status()
        time.sleep(20)
    for file in ('yuri_check.py','audit_results.py','report.py'):run(file)
    status()
