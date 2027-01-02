"""Read pre-input MAX state for the original champion test series. Audit only."""
from checkpoints import *
from assess import meter_events
a=OUT/'lane1/attempt'
d=OUT/'maxcheck'
if __name__=='__main__':
 duplicate(d)
 op=read(a/'results.json')
 targets=[op[e['n']-1]['first']+e['f']-2 for e in meter_events(a) if e.get('name')=='abc']
 start=(a/'verification/start.lua').read_text().replace((a/'verification').as_posix(),d.as_posix())
 start=start.replace('local function check()', 'local targets={'+','.join(str(u) for u in targets)+'}\nlocal function check()')
 start=start.replace('  if count%5000==0',"""  for _,p in ipairs(targets) do
   if count==p then
    local f=assert(io.open(dest..'power.csv','a'))
    f:write(table.concat({p,r(0x108171),r(0x1082e3),r(0x1081e0),w(0x1081ea),r(0x1082ba)},',')..'\\n')
    f:close()
   end
  end
  if count%5000==0""")
 launch(d,start)
