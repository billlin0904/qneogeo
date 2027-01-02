local function offline()
 assert(emu.romname()=="kof98" and emu.isreplay and emu.isonline and not emu.isreplay() and not emu.isonline(), "offline only")
end
offline()
local keys={{"Up",16},{"Down",32},{"Left",64},{"Right",128},{"Button A",1,"Fire 1","Button 1"},{"Button B",256,"Fire 2","Button 2"},{"Button C",2,"Fire 3","Button 3"},{"Button D",512,"Fire 4","Button 4"},{"Coin",4},{"Start",8}}
local function pad(table0,prefix)
    local mask=0
    for i,m in ipairs(keys) do
        local hit=table0[prefix..m[1]]
        if hit==nil and m[3] then hit=table0[prefix..m[3]] end
        if hit==nil and m[4] then hit=table0[prefix..m[4]] end
        if i<=8 and hit==nil then return nil end
        if hit==true or hit==1 then mask=mask+m[2] end
    end
    return mask
end
local function command(a,b)
 local result={}
 local template=joypad.get()
 for i,name in ipairs(keys) do
   for seat,bits in ipairs({a,b}) do
     local player="P"..seat.." "
     local value=math.floor(bits/name[2])%2==1
     local key=player..name[1]
     if template[key]==nil and name[3] then key=player..name[3] end
     if template[key]==nil and name[4] then key=player..name[4] end
     if i<=8 then assert(template[key]~=nil) end
     result[key]=value
   end
 end
 return result
end


