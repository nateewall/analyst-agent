import sys, numpy as np
import rules
from cases import Setup, rule_params_for
stats = {}
orig = rules.order_fill
def spy(E, rooms, order=rules.ORDER):
    after2 = np.maximum(0, E - rooms[:, 0] - rooms[:, 1])
    hit = after2 > 1
    st = stats.setdefault("x", [0, 0, 0, 0])
    st[0] += int((E > 1).sum())                        # fallback draws
    st[1] += int(hit.sum())                            # draws that go past taxable + pre-tax
    st[2] += int((hit & (rooms[:, 2] > 1) & (rooms[:, 3] > 1)).sum())  # ...with both Roth and HSA available
    st[3] += int((hit & (rooms[:, 3] > 1)).sum())      # ...with HSA available
    return orig(E, rooms, order)
rules.order_fill = spy
for c in sys.argv[1].split(","):
    s = Setup(c)
    for w in ("optimized", "base"):
        R = rule_params_for(s, w)
        print(c, w, "HSA start", round(float(R.b0[3])) if hasattr(R, "b0") else "?")
        stats.clear()
        rules.figures(R, s.rates("mc100"), "R7", per_path=True)
        print("   fallback draws, past taxable+pretax, with Roth&HSA, with HSA:", stats.get("x"))
