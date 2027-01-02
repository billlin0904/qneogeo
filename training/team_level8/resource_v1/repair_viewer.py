from checkpoints import *
for i in range(1,5):
 f=OUT/('chk'+str(i));duplicate(f)
 lua=(D/'check.lua').read_text().replace(D.as_posix(),f.as_posix())
 lua=lua.replace("if count%120==0 or count==23809 or count==23810 then savestate.save(dest..count..'.fs') end","if count>=56400 and count%120==0 then savestate.save(dest..count..'.fs') end")
 try:
  launch(f,lua)
 except AssertionError:
  continue
 for src in f.glob('*.fs'):
  if not (D/src.name).exists():shutil.copyfile(src,D/src.name)
 print('restored remaining checkpoints')
 break
