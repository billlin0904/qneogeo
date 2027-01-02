"""Re-evaluate only affected branches under identical devices and horizon."""
from fork_meter import *
def task(j):
 t=imports()
 with t.Match(False) as m,(FOLDER/f'{j}.jsonl').open('x',encoding='utf8') as f:
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for row in (PRIOR/'forks'/f'{j}.jsonl').read_bytes().splitlines():
   z=json.loads(row);st=z['st']
   m.c.load(ROOT/str(st['src'])/(str(st['frame'])+'.state'))
   now=state(m,st['ctx'])
   assert all(st[k]==v for k,v in now.items() if k not in ('activated','omax'))
   st.update(now)
   if st['ctx']=='space' and st['activated']:continue
   if st['ctx']=='defend':
    z['trials']['ab']=[simulate(m,st,'ab',col) for col in (*COLS,'native')]
   print(json.dumps(z),file=f,flush=True)
def main():
 FOLDER.mkdir()
 def one(j):
  with (FOLDER/f'{j}.log').open('xb') as f:
   sp.run([sys.executable,'-B',__file__,str(j)],stdout=f,stderr=sp.STDOUT,check=True,creationflags=sp.CREATE_NO_WINDOW)
 with ThreadPoolExecutor(WORKERS) as pool:list(pool.map(one,range(WORKERS)))
 a=[json.loads(r)['st'] for j in range(WORKERS) for r in (FOLDER/f'{j}.jsonl').read_bytes().splitlines()]
 save(FOLDER/'plan.json',a)
 print('contexts',len(a),'all trials',sum(len(actions(z))*5 for z in a),'new forks',sum(5 for z in a if z['ctx']=='defend'))
if __name__=='__main__':
 if len(sys.argv)==1:main()
 else:task(int(sys.argv[1]))
