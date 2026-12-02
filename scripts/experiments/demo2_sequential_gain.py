"""Research challenger: one-sided anytime evidence on predeclared, paired meeting gains.

No recommendation may rely on these numbers without new independent calibration meetings.
Adapted from bounded-mean betting (Waudby-Smith & Ramdas); not a new statistical theorem.
"""
import math

BET_FRACTIONS = (.25,.5,.75)


def log_e(gains, margin=0.0):
    """Each gain is ONE meeting average in [-1,1], in arrival order, including zeros."""
    if not -1 < margin < 1:
        raise ValueError("margin must be inside the support")
    logs=[0.0]*len(BET_FRACTIONS)
    for d in gains:
        if not isinstance(d,(int,float)) or not -1 <= d <= 1:
            raise ValueError("invalid meeting gain")
        for i,b in enumerate(BET_FRACTIONS):
            logs[i]+=math.log1p(b*(d-margin)/(1+margin))
    m=max(logs)
    return m+math.log(sum(math.exp(x-m) for x in logs)/len(logs))


def support(gains_by_baseline, *, tests, alpha=.05, margin=0):
    if not gains_by_baseline or tests<len(gains_by_baseline) or not 0<alpha<1:
        raise ValueError("declare comparison family in advance")
    if len({len(g) for g in gains_by_baseline.values()})!=1:
        raise ValueError("use the same meeting cohort for every paired comparison")
    threshold=math.log(tests/alpha)
    return all(log_e(g,margin)>=threshold for g in gains_by_baseline.values())


def sensitivity(m=6, alpha=.05):
    """Planning examples, not observed wins. Ties are interspersed at zero gain margin."""
    threshold=math.log(m/alpha)
    rows=[]
    for pattern in ((1,), (1,0,0,0), (1,-1,0,0)):
        a=[]
        first={"hoeffding":None,"betting":None}
        for i in range(1,257):
            a.append(pattern[(i-1)%len(pattern)])
            if first["hoeffding"] is None and sum(a)/i-math.sqrt(2*threshold/i)>0: first["hoeffding"]=i
            if first["betting"] is None and log_e(a)>threshold: first["betting"]=i
        rows.append(dict(pattern=pattern,first=first))
    return rows


if __name__=="__main__":
    print(sensitivity())
