from common import *
import screens,lock,evaluate_v3
if __name__=='__main__':
    lock.seal()
    lock.verify()
    for split in ('dev','check'):
        for arm in ('normal','ab'):screens.one(arm,split,10)
    evaluate_v3.pipeline(10)
