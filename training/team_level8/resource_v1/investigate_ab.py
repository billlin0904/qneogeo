from checkpoints import *
from assess import meter_events
from concurrent.futures import ThreadPoolExecutor
def verify(i):
 a=OUT/f'lane{i}/attempt'
 d=OUT/f'abtest{i}';duplicate(d)
 op=read(a/'results.json');targets=[op[e['n']-1]['first']+e['f']-2 for e in meter_events(a) if e.get('name')=='ab']
 start=(a/'verification/start.lua').read_text().replace((a/'verification').as_posix(),d.as_posix())
 start=start.replace('local function check()', 'local targets={'+','.join(str(u) for u in targets)+'}\nlocal function check()')
 start=start.replace('  if count%5000==0',"""  for _,p in ipairs(targets) do
   if count==p then savestate.save(dest..p..'.fs') end
  end
  if count==targets[#targets] then break end
  if count%5000==0""")
 start=start.replace(" src:close()", """ src:close()
 local out=assert(io.open(dest..'audit.csv','w'))
 out:write('at,delay,pad,stock,act,firstSpend,minstock,seen,blocktimer,max,firstroll\\n')
 for _,p in ipairs(targets) do
  for delay=0,12 do
   for _,k in ipairs({385,321,257,514}) do
    savestate.load(dest..p..'.fs')
    local s=r(0x1082e3)
    local x=w(0x108172)
    local z=r(0x108224)
    local max=r(0x1082ba)
    local spend=-1
    local lo=s
    local act=-1
    local roll=-1
    for i=0,43 do
     tick(i>=delay and i<delay+4 and k or 0)
     local now=w(0x108172)
     if (now>=57 and now<=62) and roll==-1 then roll=i end
     lo=math.min(lo,r(0x1082e3))
     if lo<s and spend==-1 then spend=i;act=now end
    end
    out:write(table.concat({p,delay,k,s,x,spend,lo,act,z,max,roll},',')..'\\n')
   end
  end
 end
 out:close()""")
 launch(d,start)
if __name__=='__main__':
 with ThreadPoolExecutor(3) as p:list(p.map(verify,[3,4,1]))
