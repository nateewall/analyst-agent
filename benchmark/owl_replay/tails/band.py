"""Boundary band: replay-failing paths with s_r in [need (1 - x), need) for fixed x; how many paths,
how many of Owl's extra funded paths they hold, and the corrected success. Reads out/rank_*.npz
and the rules agent's truth. usage: band.py -> out/band.txt"""
import json
import numpy as np
from tcommon import OUT, load_truth
TARGET = {"demo": 52000.0, "widow72_FL": 60000.0, "torpedo_single": 60000.0}
print(f"{'case/bank/plan':34s} " + " ".join(f"x={x:<5} n/flips/corr" for x in (0.02, 0.025, 0.03)) + "   owl succ  replay succ")
tot = {x: [0, 0, 0] for x in (0.02, 0.025, 0.03)}
for case, need in TARGET.items():
    for bank in ("mc100", "s2002x200"):
        a = np.load(f"{OUT}/rank_{bank}_{case}.npz"); t = load_truth(bank, case)
        for w in ("base", "optimized"):
            sr, okr, oko = a[f"{w}_S3_sustain"], a[f"{w}_success"], t[f"{w}_success"]
            flips = oko & ~okr
            cells = []
            for x in (0.02, 0.025, 0.03):
                band = (~okr) & (sr >= need * (1 - x))
                corr = (okr | (band & oko)).mean()
                cells.append(f"{int(band.sum()):3d}/{int((band & flips).sum()):2d}/{corr:.3f}     ")
                tot[x][0] += int(band.sum()); tot[x][1] += int((band & flips).sum()); tot[x][2] += int(flips.sum())
            print(f"{case + '/' + bank + '/' + w:34s} " + " ".join(cells) + f"   {oko.mean():.3f}     {okr.mean():.3f}")
for x, (n, c, f) in tot.items():
    print(f"x={x}: {n} paths re-solved in total, {c} of {f} flips captured")
