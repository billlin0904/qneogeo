from nash_live import Live
from chain_policy import ChainPolicy,t
from spar import folder,labels,seq,out
from ten import Ten
import focus

def load_new():
    ck=t.load(folder/'neutral_32.pt',map_location='cpu',weights_only=True)
    assert ck['actions']==labels
    model=Ten()
    model.load_state_dict(ck['model'])
    # Process-local dispatch only. The original five-action launcher is unchanged.
    focus.moves=seq
    focus.names=labels
    return model.eval()

def pick(model,e,rng):
    probs=model(t.tensor(e.obs()[None]))[0].probs[0].numpy()
    return rng.choices(range(len(probs)),weights=probs,k=1)[0]
