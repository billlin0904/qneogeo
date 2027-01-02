from pathlib import Path
import json,hashlib,sys
BASE=Path(__file__).resolve().parent
TEAM=Path('F:/Source/qneogeo/training/team_level8')
REPO=TEAM.parents[1]
OUT=Path('G:/CodexOutputs/kof98/team_meter_v1')
PRIOR=OUT
OUT=PRIOR/'revised'
FC=PRIOR.parent/'fc_team8'
TR=Path('D:/CodexOutputs/kof98/team_level8/autoplay-1798581910213')
MATRIX=TR/'test02b/source/matrix.json'
NAMES={27:'八神',2:'大門',15:'神樂'}
OLD=[FC/'run01']+[FC/f'lane{i}/attempt' for i in range(2,6)]
DELAYS=[5,37,32,14,91]
def read(p):return json.loads(p.read_bytes())
def save(p,z):
 with p.open('x',encoding='utf8') as stream:json.dump(z,stream,ensure_ascii=False,indent=1)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inventory():
 paths=[*TEAM.glob('*.py'),MATRIX,*[FC/a for a in ['bridge.py','start.py','inputs.lua','live.lua','kof98.orig','bin/fcadefbneo.exe','bin/config/fcadefbneo.ini']],*[d/a for d in OLD for a in ('results.json','finish.json','frames.csv','p1.u16','manifest.json')]]
 paths+=list((REPO/'training/chizuru/runs/v03/model').glob('*.pt'))
 paths+=list((REPO/'experiments/daimon_meter_cross/ppo10_v1/v1_5').glob('*.pt'))
 return {p.as_posix():sha(p) for p in paths}
def imports():
 sys.path.insert(0,str(TEAM))
 import team
 return team
if __name__=='__main__':
 frozen=OUT/'frozen.json'
 if frozen.exists():assert read(frozen)==inventory()
 else:
  for d,k in zip(OLD,DELAYS):
   assert read(d/'finish.json')['delay']==k
  save(frozen,inventory())
 print(len(inventory()),'hashes matched')
