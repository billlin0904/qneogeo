"""Build the second, isolated evaluation. Rerun the changed input rows only."""
from base import *
from run_fc import seal
import shutil
def build():
 assert read(OUT/'locked.json')==seal()
 dest=OUT/'revised'
 code=dest/'src';code.mkdir(parents=True)
 for i in ['base','sense','meter_moves','meter_math','fork_meter','games_meter','train_meter','play_meter','run_fc','checkpoints','probe','collect','test_meter','check_runs','assess','route_audit','report_meter','refit']:
  src=(BASE/(i+'.py')).read_text(encoding='utf-8-sig')
  if i=='base':
   src=src.replace('TEAM=BASE.parent',f"TEAM=Path('{TEAM.as_posix()}')").replace('FC=OUT.parent', "PRIOR=OUT\nOUT=PRIOR/'revised'\nFC=PRIOR.parent")
  if i=='sense':
   src=src.replace("def trigger(m):",'''def max_on(r,a):
 # MAX mode bit, as opposed to the old customer-facing move effect byte.
 return int(bool(r[a+0xe1]&16))
def trigger(m):''').replace('r[a+0x1bb]','max_on(r,a)').replace('r[b+0x1bb]','max_on(r,b)')
  if i=='meter_moves':
   src=src.replace('ab=385','ab=257')
  if i=='collect':
   src=src.replace("ROOT=OUT/'samples'","ROOT=PRIOR/'samples'")
  if i=='test_meter':
   src=src.replace("self.assertEqual(sum(len(z['trials'])*5 for z in rows),8145)", "self.assertTrue(590<=len(rows)<=598)\n  self.assertFalse(any(z['st']['ctx']=='space' and z['st']['activated'] for z in rows))")
  if i=='report_meter':
   src=src.replace('## 五組相同開場','## 五組相同開場（修正輸入後的第二輪）')
  (code/(i+'.py')).write_text(src,encoding='utf8')
 shutil.copyfile(OUT/'frozen.json',dest/'frozen.json')
if __name__=='__main__':build()
