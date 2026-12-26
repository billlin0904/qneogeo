"""Record the actual, local Python/model dependency closure. No ROM or BIOS bytes."""
import hashlib, sys, os, json
from pathlib import Path
from tempfile import TemporaryDirectory
inv_root17=Path(__file__).resolve().parent
ARM17=inv_root17 if sys.argv[1]=='new' else inv_root17.parent/'v16_1'
sys.path.insert(0,str(ARM17))
paths=set()
def record(event,args):
    if event=='open' and isinstance(args[0],str) and args[0].lower().endswith(('.json','.csv','.pt','.py')):
        paths.add(args[0])
sys.addaudithook(record)
exec((inv_root17/'headless.py').read_text(encoding='utf8'))
def run(c,r,net,neutral):
    setup(c,r,0,119,11,0)
    assert Path(sys.modules['omega_live'].__file__).resolve().parent==ARM17
    if sys.argv[1]=='new':
        import policy17
        policy17.trained();policy17.table()
    # Load the same lazy branches as in the production controller.
    for ch in (11,20,9,24,36,0):
        setup(c,r,0,119,ch,0)
        env=Arena(c)
        ram=bytearray(bytes(r))
        ram[0x8100:0x8500]=ram[0x8300:0x8500]+ram[0x8100:0x8300]
        env.p,env.d=fighters(ram);env.r=ram
        env.hist=collections.deque([env.frame(0)]*40,maxlen=40)
        bot=Live(net,98,Belief(36 if ch==36 else 0))
        bot.pad(env,lambda:0)
    import tactical16
    tactical16.trained();tactical16.tables()
    from neutral_game import lookup
    lookup()
    for mod in tuple(sys.modules.values()):
        name=getattr(mod,'__file__','') or ''
        if str(name).endswith('.py'):paths.add(name)
    inv_root17s={'project':inv_root17.parents[4], 'lab':Path('F:/Source/KOF98-Vision-Lab'),
           'session':Path('C:/Users/User/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293'),
           'fbconfig':Path('F:/Source/qneogeo-ppo-review')}
    out={}
    for name in sorted(paths):
        path=Path(name).resolve()
        if not path.is_file():continue
        for alias,base in inv_root17s.items():
            if path.is_relative_to(base):
                ref=alias+'/'+path.relative_to(base).as_posix()
                out[ref]=hashlib.sha256(path.read_bytes()).hexdigest()
                break
    print('FILES',len(out))
    (inv_root17/'results'/('imports-'+sys.argv[1]+'.json')).write_text(json.dumps(out,indent=1,sort_keys=True))
with TemporaryDirectory() as tmp:main(tmp)


