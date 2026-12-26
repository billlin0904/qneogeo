from lab import *
from holdout import gzip
def run(c,r,net,neutral_net):
    data=[]
    with (ROOT/'holdout.csv').open(encoding='utf-8-sig') as f:
        cases=[z for z in csv.DictReader(f) if z['reply']=='cpu' and z['clean']=='0']
    for z in cases:
        stem=z['opening'];root=ROOT.parent/'runs'
        meta=json.loads((root/(stem+'.json')).read_bytes())
        eng.setup(c,r,0,meta['lag'],15,0)
        with gzip.open(root/(stem+'.csv.gz'),'rt') as f:
            prefix=list(csv.DictReader(f))
        for row in prefix[:int(z['send'])-1]:c.step(int(row['pad']),0)
        assert hashlib.sha256(bytes(r)).hexdigest()==z['sha']
        _,tr=play(c,r,'cpu',2,trace=True,length=74)
        for e in tr:data.append(dict(opening=stem,send=z['send'],**dict(zip('n x y hp opp d p gap dx px contact pcontact'.split(),e))))
        print('failure',stem,[(e[0],e[5],e[6],e[7],e[10]) for e in tr if e[0]==1 or e[0]==10 or e[0]==14 or e[0]<25 and e[5:7]!=tr[e[0]-2][5:7]],flush=True)
    write('misses.csv',data)
if __name__=='__main__':eng.launch(run)
