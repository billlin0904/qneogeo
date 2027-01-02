local tx=assert(io.open(channel..'S','wb'))
local rx=assert(io.open(channel..'K','rb'))
tx:setvbuf('no')
rx:setvbuf('no')
local function screen()
 local b=gui.gdscreenshot()
 assert(b and #b==272395,'missing video')
 return b
end
local function dump()
 local chunks={}
 for i=0,15 do chunks[i+1]=string.char(unpack(memory.readbyterange(0x100000+i*4096,4096))) end
 return table.concat(chunks)
end
local log=assert(io.open(dest..'emu.log','w'))
local function mark(s) log:write(s..'\n');log:flush() end
local n=0
local function frame(a)
 offline()
 joypad.set(command(a,0))
 emu.frameadvance()
 n=n+1
 assert(emu.framecount()==n,'skipped step')
 if n>=1100 then
  local j=joypad.get()
  assert(pad(j,'P1 ')==a and pad(j,'P2 ')==0,'key mismatch')
 end
end
local function main()
 mark('offline kof98')
 emu.speedmode('turbo')
 for i=1,1099 do frame(0) end
 tx:write('RDY!')
 while true do
  local a,b=string.byte(assert(rx:read(2)),1,2)
  if b==255 then break end
  if b==254 then tx:write(screen())
  else
   local p=b%4*256+a
   frame(p)
   if n%1000==0 then mark(n) end
   local pic=b>=4
   if n==1400+delay or n==3100+delay then
    local f=assert(io.open(dest..n..'.gd','wb'));f:write(screen());f:close()
   end
   tx:write(dump())
   if pic then tx:write(screen()) end
  end
 end
 mark('finished '..n)
 tx:close();rx:close();log:close()
end
main()
