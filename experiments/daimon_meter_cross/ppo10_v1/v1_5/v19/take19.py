"""Start the frozen v1.9 AES run with an empty pursuit before the first decision."""
from pathlib import Path
wrapper=Path(__file__).with_name('play19.py').read_text(encoding='utf-8')
exec(wrapper[:wrapper.index('exec(compile(')])
# At the start of a new round neutral17.open() can run before nash_live.pad()
# sets pursuit. Match the parent's existing getattr(self,'pursuit',None).
construct='bot=Live(net,9823+games,belief)'
assert source.count(construct)==1
source=source.replace(construct,construct+";bot.pursuit=getattr(bot,'pursuit',None)")
exec(compile(source,str(v17/'arcade.py'),'exec'))
