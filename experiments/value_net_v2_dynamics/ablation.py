"""Replay-grouped dynamics ablation. Freeze model/epoch selection before scoring test frames."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "value_net_v2_baseline"
sys.path.insert(0,str(BASE))
import train as ref

VARIANTS = ("motion","contact","both")
MOTION = [f"{feature}_{lag}" for lag in (8,16) for feature in
          ("dx_self","dx_opp","gap_rate","closing","retreat_to_corner")]
CONTACT = ["since_dealt","since_taken","age_difference"]
CAP = 240


def columns(kind):
    return ref.COLUMNS + (MOTION if kind in ("both","motion") else []) + (CONTACT if kind in ("both","contact") else [])


def history(x,kind):
    """Input is one uninterrupted round (or one route); no retained state."""
    t = np.arange(len(x))
    parts = [x]
    extra = []
    if kind in ("motion","both"):
        for lag in (8,16):
            past = np.maximum(t-lag,0)
            dx = x[:,:,6]-x[past,:,6]
            opp_dx = x[:,:,7]-x[past,:,7]
            gap_change = x[:,:,10]-x[past,:,10]
            towards = dx*np.sign(x[past,:,7]-x[past,:,6])
            closing = (towards>0)&(gap_change<0)
            retreat = (towards<0)&(x[:,:,8]<x[past,:,8])
            extra.extend([dx,opp_dx,gap_change/np.maximum(1,t-past)[:,None],closing,retreat])
    if kind in ("contact","both"):
        hp = x[:,:,0]
        lost = np.diff(hp,axis=0,prepend=hp[:1])<0
        recent = np.maximum.accumulate(np.where(lost,t[:,None],-CAP),axis=0)
        taken = np.minimum(t[:,None]-recent,CAP)/CAP
        dealt = taken[:,::-1]
        extra.extend([dealt,taken,taken-dealt])
    if extra:
        parts.append(np.stack(extra,axis=-1).astype(np.float32))
    return np.concatenate(parts,axis=-1)


def load(entries,kind,device):
    samples=[]
    for r in entries:
        with np.load(ref.DATA/r["shard"]) as z:
            x,w,h,ids,frame=(z[name] for name in ("features","win","net_hp_240","round_id","frame"))
            assert list(z["columns"])==ref.COLUMNS and len(x)==r["frames"]
            assert np.all(w.sum(1)==1) and np.all(h.sum(1)==0)
            starts=np.r_[0,np.flatnonzero(np.diff(ids)!=0)+1]
            assert len(starts)==r["rounds"]==len(np.unique(ids))
            segments=[]
            for a,b in zip(starts,np.r_[starts[1:],len(x)]):
                assert np.all(np.diff(frame[a:b])==1)
                segment=history(x[a:b],kind)
                if kind in ("contact","both"):
                    assert np.all(segment[0,:,-3:]==[1,1,0])
                if kind in ("motion","both"):
                    assert np.all(segment[0,:,12:22]==0)
                segments.append(segment)
            samples.append((np.concatenate(segments),w[:,0],h[:,0]))
    return tuple(torch.from_numpy(np.concatenate(v)).to(device,torch.float32) for v in zip(*samples))


class Model(ref.ValueNet):
    def __init__(self,width):
        nn.Module.__init__(self)
        self.register_buffer("mean",torch.zeros(width))
        self.register_buffer("scale",torch.ones(width))
        self.trunk=nn.Sequential(nn.Linear(width,64),nn.LayerNorm(64),nn.ReLU(),
                                nn.Linear(64,64),nn.LayerNorm(64),nn.ReLU())
        self.win=nn.Linear(64,1,bias=False)
        self.hp=nn.Linear(64,1,bias=False)


def fit(data,device,callback):
    torch.manual_seed(ref.SEED)
    x,w,h=data
    net=Model(x.shape[-1]).to(device)
    net.mean.copy_(x.mean((0,1)))
    net.scale.copy_(x.std((0,1),unbiased=False).clamp_min(1e-6))
    opt=torch.optim.AdamW(net.parameters(),lr=.00035,weight_decay=.0001)
    for epoch in range(1,ref.EPOCHS+1):
        net.train()
        for idx in torch.randperm(len(x),device=device).split(ref.BATCH):
            logits,delta=net(x[idx])
            loss=F.binary_cross_entropy_with_logits(logits,w[idx])+ref.HP_WEIGHT*F.smooth_l1_loss(delta,h[idx]/ref.HP_SCALE)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        net.eval()
        callback(epoch,net)


def read_csv(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def score(net,data):
    return ref.metrics(*ref.predict(net,data[0]),*data[1:])


def paired_errors(per,test):
    """Resample complete replays, retaining original per-frame weighting within a draw."""
    lookup={(r["variant"],r["replay"]):r for r in per}
    counts=np.array([r["frames"] for r in test])
    draws=np.random.default_rng(ref.SEED).integers(len(test),size=(5000,len(test)))
    result=[]
    for kind in VARIANTS:
        for metric in ("mae","rmse"):
            means=[]
            for name in ("baseline",kind):
                vals=np.array([float(lookup[name,r["replay_id"]][metric]) for r in test])
                if metric=="rmse":
                    vals=vals**2
                sampled=(counts*vals)[draws].sum(1)/counts[draws].sum(1)
                means.append(np.sqrt(sampled) if metric=="rmse" else sampled)
            low,high=np.quantile(means[1]-means[0],[.025,.975])
            result.append(dict(variant=kind,metric=metric,ci_low=low,ci_high=high))
    ref.write_csv(HERE/"paired_error_intervals.csv",result)


def run():
    info=json.loads((BASE/"metrics.json").read_bytes())
    assert hashlib.sha256((BASE/"value_net_v2.pt").read_bytes()).hexdigest()==info["checkpoint_sha256"]
    index=json.loads((ref.DATA/"index.json").read_bytes())
    train=[r for r in index if r["split"]=="train"]
    test=[r for r in index if r["split"]=="test"]
    assert len({r["replay_id"] for r in train+test})==32
    assert (len(train),sum(r["rounds"] for r in train),len(test),sum(r["rounds"] for r in test))==(26,327,6,77)
    inner_ids=set(info["inner_val_ids"])
    inner=[r for r in train if r["replay_id"] not in inner_ids]
    val=[r for r in train if r["replay_id"] in inner_ids]
    assert len(inner)==21 and len(val)==5
    device="cuda" if torch.cuda.is_available() else "cpu"
    validation=[dict(variant="baseline",**r) for r in read_csv(BASE/"inner_validation.csv")]
    epochs={"baseline":info["epoch"]}
    best={}
    for kind in VARIANTS:
        sub=load(inner,kind,device)
        hold=load(val,kind,device)
        values=[]
        def validate(e,net):
            values.append(dict(variant=kind,epoch=e,**score(net,hold)))
        fit(sub,device,validate)
        del sub,hold
        row=min(values,key=lambda r:r["joint"])
        epochs[kind],best[kind]=row["epoch"],row["joint"]
        validation.extend(values)
    winner=min(best,key=best.get)
    selection=dict(variant=winner,rule="lowest inner-validation joint loss among dynamic variants",
                   epochs=epochs,inner_val_ids=sorted(inner_ids),best_dynamic_losses=best,seed=ref.SEED)
    (HERE/"selection.json").write_text(json.dumps(selection,indent=2),encoding="utf8")
    print("TRAIN-ONLY SELECTION",winner,epochs,flush=True)
    ref.write_csv(HERE/"inner_validation.csv",validation)
    curves=[dict(variant="baseline",**r) for r in read_csv(BASE/"convergence.csv")]
    per=[dict(variant="baseline",**r) for r in read_csv(BASE/"test_by_replay.csv")]
    scores=[]
    def summarize(kind,e,m):
        scores.append(dict(variant=kind,epoch=e,**{key:m[key] for key in ("auc","mae","rmse","bce","huber_scaled","joint")}))
    summarize("hp_logistic_and_zero","",info["baseline"])
    summarize("baseline",info["epoch"],info["test"])
    for kind in VARIANTS:
        alltrain=load(train,kind,device)
        states=[]
        def snapshot(e,net):
            states.append({k:v.detach().to("cpu",copy=True) for k,v in net.state_dict().items()})
        fit(alltrain,device,snapshot)
        epoch=epochs[kind]
        torch.save(dict(weights=states[epoch-1],variant=kind,columns=columns(kind),hp_scale=ref.HP_SCALE,
                        epoch=epoch,seed=ref.SEED),HERE/(kind+".pt"))
        hold=load(test,kind,device)
        net=Model(len(columns(kind))).to(device).eval()
        for e,state in enumerate(states,1):
            net.load_state_dict(state)
            for split,d in (("train",alltrain),("test",hold)):
                m=score(net,d)
                curves.append(dict(variant=kind,epoch=e,split=split,**m))
                if e==epoch and split=="test":
                    summarize(kind,e,m)
        net.load_state_dict(states[epoch-1])
        logits,dh=ref.predict(net,hold[0])
        pos=0
        for r in test:
            sl=slice(pos,pos+r["frames"])
            per.append(dict(variant=kind,replay=r["replay_id"],rounds=r["rounds"],
                            **ref.metrics(logits[sl],dh[sl],hold[1][sl],hold[2][sl])))
            pos=sl.stop
        del alltrain,hold
        print("SCORED",kind,flush=True)
    ref.write_csv(HERE/"test_metrics.csv",scores)
    ref.write_csv(HERE/"convergence.csv",curves)
    ref.write_csv(HERE/"test_by_replay.csv",per)
    paired_errors(per,test)


if __name__=="__main__":
    run()
