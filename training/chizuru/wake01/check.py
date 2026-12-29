"""Read-only verification of input and output integrity for the wake01 tests."""
from link import *
def rows(path):
    with (OUT/path).open() as f:return list(csv.DictReader(f))
def main():
    before=json.loads((OUT/'before.json').read_bytes())
    assert all(digest(ROOT/k)==v for k,v in before.items())
    links=rows('links.csv')
    assert len(links)==3040
    for r in links:
        if r['mode']=='guard':
            assert r['success']=='1' and r['spent']=='0' and r['stop']=='41'
        elif r['route'] in ['2A_'+k for k in 'ABCD']:
            assert r['peak']=='2' and any(x[1]==142 for x in json.loads(r['blocks']))
            if r['mode']=='confirm':assert r['spent']=='0'
        else:assert int(r['success'])==int(r['route']=='2A_direct' or int(r['wall']))
    for r in rows('no_guard.csv'):
        assert [hit[5] for hit in json.loads(r['hits'])]==([1,2,1,2] if int(r['wall']) else [1,2,1])
    for folder in ['timing','timing_h6']:
        sweep=[r for p in (OUT/folder).glob('*.csv') for r in rows(p)]
        assert len(sweep)==5472 and not any(int(r['hit_frame']) for r in sweep)
    oki=rows('oki_verified.csv')
    assert len(oki)==1968
    for name,d,codes in [('low_seal','stand',[97,88,178]),('overhead','low',[211]),('hopD','low',[123,98,212])]:
        g=[r for r in oki if r['route']==name and r['defense']==d]
        assert len(g)==12
        for r in g:
            assert [(a[1],a[4]) for a in json.loads(r['hits'])]==list(zip(codes,range(1,len(codes)+1)))
    assert len(rows('video_frames.csv'))==1125
    print('verified',len(before),'unchanged historical files,',len(links),'link trials,',len(oki),'wake trials')
if __name__=='__main__':main()
