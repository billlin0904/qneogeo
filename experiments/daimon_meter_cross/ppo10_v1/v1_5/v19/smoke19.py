"""Check the GUI binding and dependencies without opening a window or starting a run."""
from pathlib import Path
import hashlib
import sys
import ast
base=Path(__file__).resolve().parent
wrapper=base/'play19.py'
code=wrapper.read_text(encoding='utf8')
ctx=dict(__file__=str(wrapper))
exec(code[:code.index('exec(compile(')],ctx)
live=ctx['source']
compile(live,str(wrapper),'exec')
exec(live[:live.index('with TemporaryDirectory() as tmp:main(tmp)')],ctx)
assert ctx['Live'].__module__=='live19'
assert Path(sys.modules['omega_live'].__file__).resolve()==base.parent/'v17'/'omega_live.py'
assert 'dest=B19/' in live
from policy18 import load
assert load()[1][36,1,159,2]['level']=='mid'
print('entry OK',ctx['Live'].__module__,len(load()[1]))

