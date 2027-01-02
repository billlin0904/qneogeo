"""Isolated local AES experiment, leaves the v1 snapshots untouched."""
import os,sys,json,csv,time,random,hashlib,subprocess as sp
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[var]='1'
HERE=Path(__file__).resolve().parent
ROOT=Path('G:/CodexOutputs/kof98/team_meter_v2')
V1=ROOT.parent/'team_meter_v1'
REV=V1/'revised'
sys.path[:0]=[str(REV/'src'),str(HERE.parent)]
from base import TEAM,TR,sha,read,save,MATRIX,NAMES
from sense import state,trigger,guard,ORDER,stock_after,CAP,max_on
from collect import DEV
TRAIN,VALID=DEV[:12],DEV[12:]
TEST=[5,14,23,32,39,46,57,65,74,91,106]
STARTERS={27:{97,98},2:{80,98},15:{106,107,97}}
def source(d):return TR/('test02' if d in DEV else 'test02b')/('d%03d'%d)
def snap(st):
 return (ROOT/'hits' if st['ctx']=='confirm' else V1/'samples')/str(st['src'])/(str(st['frame'])+'.state')
def boot():
 import team as t
 t.torch.set_num_threads(1);t.cv2.setNumThreads(1)
 return t
def frozen():
 paths=[*TEAM.glob('*.py'),*REV.glob('*.pt'),*V1.glob('*.pt'),*(REV/'src').glob('*.py'),*REV.glob('*.json'),*V1.glob('*.json'),MATRIX]
 for d in TEST+DEV:
  paths.extend(source(d)/x for x in ('frames.csv','results.json','finish.json','manifest.json'))
 for folder in (REV,V1):
  for i in range(1,6):
   paths.extend(folder/f'lane{i}/attempt'/n for n in ('frames.csv','finish.json','meter.jsonl','p1.u16'))
 paths.extend(Path(k) for k in read(V1/'frozen.json'))
 return {str(k):sha(k) for k in paths}
def command(script,args,log):
 with log.open('xb') as f:
  sp.run([sys.executable,'-B','-u',str(script),*map(str,args)],cwd=HERE,stdout=f,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW,check=True)
def stage_at(d,n):
 g=read(source(d)/'results.json')[n-1]
 return dict(stage=g['stage'],targets=g['targets'],wins=g['points'][0]-int(g['outcome']!='L'),losses=g['points'][1]-int(g['outcome']!='W'))
def hit(m,last):
 h,q,x,y,g,c,s,z,flag=m.sample()
 w=m.r[m.me+112]
 return bool(last is not None and x in STARTERS.get(w,()) and s and 0<q<last and c==1 and h and not flag)
