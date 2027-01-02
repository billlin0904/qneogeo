from checkpoints import *
from datetime import datetime
def script(folder,first):
 text=(FC/'lane3/attempt/verification/start.lua').read_text()
 mark=text.split('local function check()')[0].replace((FC/'lane3/attempt/verification').as_posix(),folder.as_posix()).replace('local fast=true','local fast=false')
 return mark+f'local first={first}\nlocal states=[[{D.as_posix()}/]]\n'+"""
local function validate(a)
 if r(0x10a83a)~=a[2] then return 0 end
 if a[3] then
  local actual={r(0x108171),r(0x108371),hp(0x108239),hp(0x108439),w(0x108172),w(0x108372),math.abs(signed(0x108118)-signed(0x108318)),r(0x1082e3),r(0x108470)}
  for j=1,#actual do if actual[j]~=a[j+2] then return j end end
 end
end
local function check()
 snap('start '..first)
 emu.frameadvance()
 local f=assert(io.open(source..'verify.dat','r'))
 for i=1,first do f:read('*l') end
 savestate.load(states..first..'.fs')
 local n=first
 local lost=nil
 for line in f:lines() do
  n=n+1
  local a={}
  for x in line:gmatch('%d+') do a[#a+1]=tonumber(x) end
  tick(a[1])
  local err=validate(a)
  if err and not lost then lost=n; snap('diff '..n..' field '..err) end
  if lost and (n%120==0 or n==23809 or n==23810) then
   offline()
   savestate.load(states..n..'.fs')
   assert(validate(a)==nil,'checkpoint mismatch')
   snap('restored '..n)
   lost=nil
  end
  if n%300==0 or n==23815 then snap('at '..n) end
 end
 f:close()
 snap('end '..n)
end
check()
"""
if __name__=='__main__':
 first=int(sys.argv[1])
 d=OUT/('viewer'+datetime.now().strftime('%H%M%S'));duplicate(d,True)
 f=d/'watch.lua';f.write_text(script(d,first),encoding='ascii')
 print(d)
