"""A second policy head for short tactical exchanges. Inputs are facing-relative."""

import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ROWS={
 'wallair':'guard 5D head head_roll head_stump head_cloud',
 'air':'guard 5D 5C head head_roll head_stump head_cloud',
 'near':'guard 5C outer tenchi ukemi counter 6A_counter 6A_tenchi storm hell',
 'wall':'guard head quake quake_stump stump tenchi outer storm hell',
 'guard':'guard cd 5C outer tenchi storm counter',
 'gap':'guard cd 5C tenchi storm counter',
 'wave':'guard ab outer ukemi',
 'whiff':'guard 5C 5D head'
}
ROWS={k:v.split() for k,v in ROWS.items()}
ACT=list(dict.fromkeys(m for ms in ROWS.values() for m in ms))
COLS={'wallair':['empty','C','D'],'air':['empty','C','D'],'near':['high','low','jump','jab','heavy','lateD','lateGrab'],
      'wall':['stand','low','jump','jab','roll','crouch'],'guard':['stand','low','jump','jab','heavy'],
      'gap':['stop','chain','delay','restart'],'wave':['light','heavy'],'whiff':['back','low','jab']}
METER={'storm','hell','cd'}
def inputs(name,s):
    from moves import command
    from roll import orient
    def move(k,b):return list(command(k,b,s))
    if name=='guard':return [64 if s==1 else 128]*20
    if name=='ab':return [257]*2
    if name=='cd':return [514]*3
    if name in ('5C','5D'):return [2 if name=='5C' else 512]*3+[0]*2
    if name.startswith('head'):return [orient(162,s)]*6
    if name.startswith('6A'):return move('tama','A')+[0]*44+move('ukemi','B')+[0]*35
    if name=='quake_stump':name='quake'
    return move(name,'C' if name in ('tenchi','stump','hell') else 'A' if name in ('quake','cloud') else 'B')
def waiting(ctx,m):
    if m in ('cd','guard'):return 0
    if ctx=='gap':return {'5C':24,'tenchi':26}.get(m,20)
    if ctx=='guard':return 20 if m=='storm' else 24
    return 0
def profile(ch,ex):return f'{ch:02d}-{ex}'

def landing(form):
    return 59 if form in ('01-0','10-0','11-0','16-0','16-1') else 56

