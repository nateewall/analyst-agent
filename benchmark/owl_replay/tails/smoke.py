import time

from tcommon import *
for case in ["demo", "widow72_FL", "torpedo_single"]:
    t = time.perf_counter()
    s = Setup(case)
    print(case, "setup", round(time.perf_counter() - t, 2), "target", s.target, "N", s.P["base"].N)
    for bank in ["mc100", "s2002x200"]:
        R = s.rates(bank)
        tr = load_truth(bank, case)
        for w in PLANS:
            st = stats(s.P[w], R)
            sr = sustainable(s.P[w], R)
            print(f"  {bank} {w}: replay succ {st['success'].mean():.3f} owl {tr[w+'_success'].mean():.3f} "
                  f"sr p10 {np.quantile(sr,0.1):.0f} owl p10 {np.quantile(tr[w+'_spending'],0.1):.0f} max sr/need {sr.max()/s.target:.2f} "
                  f"spearman(sr, owl) {spearman(sr, tr[w+'_spending']):.3f} sr>owl max {np.max(sr-tr[w+'_spending']):.0f}")
