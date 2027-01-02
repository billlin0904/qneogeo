"""Local offline replay launcher using existing user-owned emulator and original inputs."""
from checkpoints import *
import re
DUMP=OUT/'lane4/attempt'
VIEW=OUT/'clear_view'
def make():
 assert read(DUMP/'verified.json')['frames']==81601
 assert all(sha(DUMP/k)==v for k,v in read(DUMP/'verified.json')['hashes'].items())
 code=(DUMP/'verification/start.lua').read_text()
 for j in range(4):
  store=OUT/f'clear_points{j}'
  duplicate(store)
  staging=code.replace((DUMP/'verification').as_posix(),store.as_posix())
  staging=staging.replace("if count%5000==0", """if count%120==0 or count==81601 then savestate.save(dest..count..'.fs') end
  if count%5000==0""")
  try:
   launch(store,staging)
  except AssertionError:continue
  assert all((store/f'{n}.fs').exists() for n in range(120,81602,120))
  break
 else:raise RuntimeError('could not verify reconstruction')
 duplicate(VIEW,True)
 for full in (True,False):
  tag='full' if full else 'boss'
  first=0 if full else 73680
  body=code.replace((DUMP/'verification').as_posix(),VIEW.as_posix()).replace('local fast=true','local fast=false')
  body=body.replace("dest..'verify.log'","dest..'"+tag+".log'")
  body=body[:body.index('local function check()')]+f'local first={first}\nlocal states=[[{store.as_posix()}/]]\n'+"""
local function check()
 offline()
 snap('start '..first)
 if first>0 then emu.frameadvance();savestate.load(states..first..'.fs')
 else for i=1,1099 do tick(0) end end
 local src=assert(io.open(source..'verify.dat','r'))
 for i=1,first do src:read('*l') end
 local n=first
 local lost=false
 for line in src:lines() do
  n=n+1
  local a={}
  for x in line:gmatch('%d+') do a[#a+1]=tonumber(x) end
  tick(a[1])
  local diff=r(0x10a83a)~=a[2]
  if a[3] then
   local actual={r(0x108171),r(0x108371),hp(0x108239),hp(0x108439),w(0x108172),w(0x108372),math.abs(signed(0x108118)-signed(0x108318)),r(0x1082e3),r(0x108470)}
   for j=1,#actual do if actual[j]~=a[j+2] then diff=true end end
  end
  if diff and not lost then lost=true; snap('diff '..n) end
  if lost and (n%120==0 or n==81601) then
   offline()
   savestate.load(states..n..'.fs');snap('restored '..n);lost=false
  end
  if n%3000==0 then snap('at '..n) end
 end
 src:close()
 snap('end '..n)
end
check()
"""
  (VIEW/(tag+'.lua')).write_text(body,encoding='ascii')
  (OUT/('Watch-'+tag+'.cmd')).write_text('@echo off\nsetlocal\ncd /d "%~dp0clear_view" || exit /b 1\n".\\fcadefbneo.exe" kof98 "'+VIEW.as_posix()+'/'+tag+'.lua"\n',encoding='ascii')
 # Test the actual boss script accelerated, with isolated config/log paths only.
 test=OUT/'view_check'
 duplicate(test,True)
 lua=(VIEW/'boss.lua').read_text().replace(VIEW.as_posix(),test.as_posix()).replace("dest..'boss.log'","dest..'details.log'").replace("snap('start '..first)","emu.speedmode('turbo');snap('start '..first)")+"local f=io.open(dest..'verify.log','w');f:write('complete');f:close()\n"
 launch(test,lua)
 assert (test/'details.log').read_text().strip().endswith('end 81601')
 print((test/'details.log').read_text())
if __name__=='__main__':make()
