"""Train the two-head baseline. Select the epoch on training replays only."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from torch import nn
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data/winrate_value_net_v2"
COLUMNS = ["hp_self", "hp_opp", "hp_diff", "meter_self", "meter_opp", "meter_diff",
           "world_x_self", "world_x_opp", "corner_dist_self", "corner_dist_opp", "distance", "seconds"]
SEED, EPOCHS, BATCH, HP_SCALE, HP_WEIGHT = 98, 8, 2048, 16., .5


class ValueNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("mean",torch.zeros(12))
        self.register_buffer("scale",torch.ones(12))
        self.trunk = nn.Sequential(nn.Linear(12,64), nn.LayerNorm(64), nn.ReLU(),
                                   nn.Linear(64,64), nn.LayerNorm(64), nn.ReLU())
        self.win = nn.Linear(64,1,bias=False)
        self.hp = nn.Linear(64,1,bias=False)

    def forward(self, pair):
        h = self.trunk((pair-self.mean)/self.scale)
        d = (h[:,0]-h[:,1])*.5
        return self.win(d).squeeze(1), self.hp(d).squeeze(1)


def load_rows(root, entries, device):
    parts = []
    for row in entries:
        with np.load(root/row["shard"],allow_pickle=False) as z:
            x,w,h = z["features"],z["win"],z["net_hp_240"]
            if (list(z["columns"])!=COLUMNS or len(x)!=row["frames"] or
                    not np.all(w.sum(1)==1) or not np.all(h.sum(1)==0)):
                raise ValueError(f"invalid shard {row['replay_id']}")
            parts.append((x,w[:,0],h[:,0]))
    return tuple(torch.from_numpy(np.concatenate(v)).to(device,torch.float32) for v in zip(*parts))


@torch.inference_mode()
def predict(net,x):
    outputs=[torch.stack(net(part),dim=1) for part in x.split(8192)]
    a,b=torch.cat(outputs).unbind(1)
    return a,b


def metrics(logits, raw_hp, win, hp):
    bce=F.binary_cross_entropy_with_logits(logits,win).item()
    huber=F.smooth_l1_loss(raw_hp,hp/HP_SCALE).item()
    p=logits.sigmoid()
    pred=raw_hp*HP_SCALE
    err=pred-hp
    # AUC and ECE pool both seats. Symmetric losses are identical for either seat.
    probs=torch.cat([p,1-p]).cpu().numpy()
    truth=torch.cat([win,1-win]).cpu().numpy()
    bins=np.minimum((10*probs).astype(int),9)
    count=np.bincount(bins,minlength=10)
    cal=np.bincount(bins,weights=probs-truth,minlength=10)
    return dict(bce=bce,huber_scaled=huber,joint=bce+HP_WEIGHT*huber,
                auc=float(roc_auc_score(truth,probs)),brier=float((p-win).square().mean()),
                ece=float(np.abs(cal[count>0]).sum()/len(probs)),
                mae=float(err.abs().mean()),rmse=float(err.square().mean().sqrt()),
                r2=1-float(err.square().mean()/hp.square().mean()))


def fit(data,device,callback):
    torch.manual_seed(SEED)
    net=ValueNet().to(device)
    x,w,h=data
    net.mean.copy_(x.mean((0,1)))
    net.scale.copy_(x.std((0,1),unbiased=False).clamp_min(1e-6))
    opt=torch.optim.AdamW(net.parameters(),lr=.00035,weight_decay=.0001)
    for epoch in range(1,EPOCHS+1):
        net.train()
        for idx in torch.randperm(len(x),device=device).split(BATCH):
            logits,hp=net(x[idx])
            loss=F.binary_cross_entropy_with_logits(logits,w[idx])+HP_WEIGHT*F.smooth_l1_loss(hp,h[idx]/HP_SCALE)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        net.eval()
        callback(epoch,net)


def write_csv(path,rows):
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=DATA)
    args=parser.parse_args()
    index=json.loads((args.data/"index.json").read_bytes())
    train=[r for r in index if r["split"]=="train"]
    test=[r for r in index if r["split"]=="test"]
    if ((len(train),len(test),sum(r["rounds"] for r in train),sum(r["rounds"] for r in test))!=(26,6,327,77)
            or len({r["replay_id"] for r in train+test})!=32):
        raise ValueError("unexpected replay split")
    device="cuda" if torch.cuda.is_available() else "cpu"
    inner_ids=set(np.random.default_rng(SEED).choice(sorted(r["replay_id"] for r in train),5,replace=False))
    inner=load_rows(args.data,[r for r in train if r["replay_id"] not in inner_ids],device)
    val=load_rows(args.data,[r for r in train if r["replay_id"] in inner_ids],device)
    tuning=[]
    def validate(epoch,net):
        tuning.append(dict(epoch=epoch,**metrics(*predict(net,val[0]),*val[1:])))
    fit(inner,device,validate)
    chosen=min(tuning,key=lambda r:r["joint"])["epoch"]
    print(f"training-only validation selected epoch {chosen}/{EPOCHS}",flush=True)
    del inner,val
    data=load_rows(args.data,train,device)
    states=[]
    def snapshot(epoch,net):
        states.append({k:v.detach().to("cpu",copy=True) for k,v in net.state_dict().items()})
    fit(data,device,snapshot)
    checkpoint=dict(weights=states[chosen-1],columns=COLUMNS,hp_scale=HP_SCALE,epoch=chosen,seed=SEED)
    torch.save(checkpoint,HERE/"value_net_v2.pt")
    # Test trajectories are descriptive and are computed only after the checkpoint is frozen.
    hold=load_rows(args.data,test,device)
    net=ValueNet().to(device).eval()
    curves=[]
    for epoch,state in enumerate(states,1):
        net.load_state_dict(state)
        for split,d in [("train",data),("test",hold)]:
            curves.append(dict(epoch=epoch,split=split,**metrics(*predict(net,d[0]),*d[1:])))
    write_csv(HERE/"convergence.csv",curves)
    write_csv(HERE/"inner_validation.csv",tuning)
    dx=data[0][:,0,2].cpu().numpy()
    labels=data[1].cpu().numpy()
    logistic=LogisticRegression(fit_intercept=False).fit(np.r_[dx,-dx].reshape(-1,1),np.r_[labels,1-labels])
    coef=float(logistic.coef_[0,0])
    base=metrics(hold[0][:,0,2]*coef,torch.zeros_like(hold[2]),*hold[1:])
    net.load_state_dict(states[chosen-1])
    a,b=predict(net,hold[0])
    pos=0
    per=[]
    for row in test:
        sl=slice(pos,pos+row["frames"])
        per.append(dict(replay=row["replay_id"],rounds=row["rounds"],**metrics(a[sl],b[sl],hold[1][sl],hold[2][sl])))
        pos=sl.stop
    write_csv(HERE/"test_by_replay.csv",per)
    meta=dict(epoch=chosen,inner_val_ids=sorted(inner_ids),device=device,
              gpu=torch.cuda.get_device_name() if device=="cuda" else None,torch=str(torch.__version__),
              checkpoint_sha256=hashlib.sha256((HERE/"value_net_v2.pt").read_bytes()).hexdigest(),
              train=curves[2*(chosen-1)],test=curves[2*(chosen-1)+1],baseline=base,hp_logistic_coef=coef)
    (HERE/"metrics.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
