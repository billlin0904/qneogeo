"""After the model freeze, replay each fixed delay on the validation grid.

Keep the exact FBNeo fork, attacks and holdout lag. These results are for
diagnosis only and are excluded by the training-file allowlist.
"""
from pathlib import Path
path=Path(__file__).resolve().parent/'sweep19.py'
source=path.read_text(encoding='utf-8')
old="training=task in ('trainset','extra')"
assert source.count(old)==1
source=source.replace(old,"assert task=='timings';training=True")
exec(compile(source,str(path),'exec'))
