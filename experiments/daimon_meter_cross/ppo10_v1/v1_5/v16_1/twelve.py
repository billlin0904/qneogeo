import torch as t
from torch import nn
from torch.distributions import Categorical

class Twelve(nn.Module):
    def __init__(self):
        super().__init__()
        self.cnn=nn.ModuleList([nn.Sequential(nn.Conv1d(10,16,3,padding=1),nn.SiLU(),
          nn.Conv1d(16,16,5,stride=2,padding=2),nn.SiLU(),nn.AdaptiveAvgPool1d(4),nn.Flatten()) for _ in range(3)])
        self.core=nn.Sequential(nn.Linear(192+12,96),nn.Tanh(),nn.Linear(96,64),nn.Tanh())
        self.head=nn.Linear(64,12)
        self.v=nn.Linear(64,1)
    def forward(self,h):
        feats=[]
        for i,net in enumerate(self.cnn):
            x=h[:,-(36 if i else 40):,i]
            feats.append(net(((x[:,None,:]>>t.arange(10)[None,:,None])&1).float()))
        _,d,p,g,y,hp,opp=h[:,-1].T
        guard=(d>=30)&(d<40)
        air=(y.abs()>3)|((p>=3)&(p<=20))
        free=(d<30)|((d>=45)&(d<=47))
        mask=(g<=84)&free&~air
        z=t.stack([g/160,y/60,hp/103,opp/103,(g-h[:,-6,3])/40,
                  guard,air,p>=80,p==115,p==154,mask,g<=60],1)
        b=self.core(t.cat(feats+[z],1))
        logits=self.head(b)
        logits[:,4]=logits[:,4].masked_fill(~mask,-1e8)
        logits[:,2:4]=logits[:,2:4].masked_fill(guard[:,None],-1e8)
        mobile=(d<=2)|((d>=21)&(d<=23))|(d==46)|(d==47)
        danger=(p==115)|air
        allowed=t.stack([g<=52,(g>=48)&(g<=116),(g<=85),(g>=68)&(g<=132),g>=88,(g>=58)&(g<=132),(g>=80)&(g<=148)],1)
        allowed &= mobile[:,None] & ~danger[:,None]
        allowed[:,2] |= mobile & (g<76) & (y< -10) & (y> -56)
        logits[:,5:]=logits[:,5:].masked_fill(~allowed,-1e8)
        logits[:,2:5]=logits[:,2:5].masked_fill(danger[:,None],-1e8)
        return Categorical(logits=logits),self.v(b).flatten()

