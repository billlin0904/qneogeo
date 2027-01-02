local r=memory.readbyte
local w=memory.readword
local function hp(a)
 local y=r(a)
 return y>=128 and 0 or y+1
end
local function signed(a)
 local n=w(a)
 if n>=32768 then n=n-65536 end
 return n
end
local function snap(t)
 local f=assert(io.open(dest..'verify.log','a'));f:write(t..'\n');f:close()
end
local function tick(k)
 offline()
 joypad.set(command(k,0))
 emu.frameadvance()
end
local function check()
 if fast then emu.speedmode('turbo') end
 for i=1,1099 do tick(0) end
 local src=assert(io.open(source..'verify.dat','r'))
 local count=0
 local active=0
 for line in src:lines() do
  local a={}
  for x in line:gmatch('%d+') do a[#a+1]=tonumber(x) end
  count=count+1
  tick(a[1])
  if r(0x10a83a)~=a[2] or emu.framecount()~=1099+count then snap('clock mismatch '..count);return end
  if a[3] then
   active=active+1
   local actual={r(0x108171),r(0x108371),hp(0x108239),hp(0x108439),w(0x108172),w(0x108372),math.abs(signed(0x108118)-signed(0x108318)),r(0x1082e3),r(0x108470)}
   for j=1,#actual do
    if actual[j]~=a[j+2] then snap('divergence '..count..' index '..j..' got '..actual[j]..' expected '..a[j+2]);return end
   end
  end
  if count%5000==0 then snap('ok '..count) end
 end
 src:close()
 snap('complete '..count..' '..active)
end
check()
