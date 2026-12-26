"""Reuse the frozen AES Level 8 harness. Pass the current live class to fight()."""
from pathlib import Path
import sys
B18=Path(__file__).resolve().parent
ARM17=B18.parent/'v17'
if len(sys.argv)<2:sys.argv.append('new')
exec((ARM17/'headless.py').read_text(encoding='utf8'))
def launch(fn):
    global run,tmp
    run=fn
    with TemporaryDirectory() as tmp:main(tmp)
