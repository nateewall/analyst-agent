"""Independent recount of the full married run's headline numbers from raw cells.

Rule failure at band b on a path: V0 spending < T*(1-b) and Owl F03 spending > T*(1+b).
Pairs each replay cell with the F03 truth cell of the same case/plan/scenario (mc100 bank).
"""
import json, os, re, sys, glob
from collections import defaultdict
import numpy as np

M = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
R, TR = f'{M}/raw/replay', f'{M}/raw/truth'
BM = 0.00440162
SPECS = ['IV-1', 'BU-4', 'IV-2', 'IV-3', 'IV-5', 'IV-7', 'BR-7', 'SR-2', 'SR-3']
T2 = ['age_gap_couple', 'big_ira_couple', 'couple50', 'couple_doc', 'modest_couple', 'tests_couple']

_cache = {}
def load(p):
    if p not in _cache:
        _cache[p] = json.load(open(p)) if os.path.exists(p) else None
    return _cache[p]

def arr(x, dt=float):
    return np.array([np.nan if v is None else v for v in x], dt)

def cells(case, scen=None):
    """yield (plan, scen, truth dict) for ok F03 truth cells of a case."""
    for tf in sorted(glob.glob(f'{TR}/{case}/*__mc100__owl-F03.json')):
        plan, s = os.path.basename(tf).split('__')[:2]
        if scen and s != scen:
            continue
        t = load(tf)
        if t and t.get('status') == 'ok':
            yield plan, s, t

def tally(cases, variants, scen=None, plans=('optimized', 'base')):
    out = {v: defaultdict(int) for v in variants}
    owl = defaultdict(int)
    for c in cases:
        for plan, s, t in cells(c, scen):
            if plan not in plans:
                continue
            osp = arr(t['per_path']['spending'])
            osu = np.array(t['per_path']['success'], bool)
            for v in variants:
                d = load(f'{R}/{c}/{plan}__{s}__mc100__{v}.json')
                if not d or d.get('status') != 'ok':
                    continue
                T = d['target']
                sp = arr(d['per_path']['spending'])
                ok = np.array(d['per_path']['success'], bool)
                o = out[v]
                o['n'] += len(ok); o['fail'] += int((~ok).sum())
                o['rule01'] += int(((sp < T * (1 - 1e-3)) & (osp > T * (1 + 1e-3))).sum())
                o['rulebm'] += int(((sp < T * (1 - BM)) & (osp > T * (1 + BM))).sum())
                if v == variants[0]:
                    owl['n'] += len(osu); owl['fail'] += int((~osu).sum())
    return out, owl

def recs(prefix_list, suffix=''):
    res = []
    for sp in prefix_list:
        for d in sorted(glob.glob(f'{TR}/{sp}_r*{suffix}')):
            name = os.path.basename(d)
            if re.fullmatch(re.escape(sp) + r'_r\d+' + re.escape(suffix), name) and any(True for _ in cells(name)):
                res.append(name)
    return res

def show(label, out, owl):
    v0 = out.get('V0')
    line = f"{label:34s} owl {100*owl['fail']/max(1,owl['n']):6.2f}% (n={owl['n']})"
    print(line)
    for v, o in out.items():
        if not o['n']:
            continue
        print(f"   {v:5s} fail {100*o['fail']/o['n']:6.2f}%  n={o['n']:7d}  rule@0.1% {o['rule01']:5d} ({100*o['rule01']/o['n']:.3f}/100)  rule@bm {o['rulebm']:4d}")

def main():
    m1 = recs(SPECS)
    print('M1 records ok:', len(m1))
    show('M1 pooled', *tally(m1, ['V0', 'V6', 'V7', 'VM1', 'VM5']))
    show('M1 optimized VM4', *tally(m1, ['V0', 'VM4'], plans=('optimized',)))
    for sp in SPECS:
        rs = [r for r in m1 if r.startswith(sp + '_')]
        show(f'M1 {sp} ({len(rs)})', *tally(rs, ['V0']))
    sv = recs(SPECS, '@single')
    print('single versions ok:', len(sv))
    show('single versions', *tally(sv, ['V0', 'V6', 'V7']))
    # T6 paired: married records with an ok single version
    paired = [s.replace('@single', '') for s in sv]
    om, _ = tally(paired, ['V0']); osg, _ = tally(sv, ['V0'])
    print(f"T6 paired ({len(paired)} records): married rule@0.1% {om['V0']['rule01']} vs single {osg['V0']['rule01']};"
          f" per 100 {100*om['V0']['rule01']/om['V0']['n']:.3f} vs {100*osg['V0']['rule01']/osg['V0']['n']:.3f}"
          f" diff {100*(om['V0']['rule01']/om['V0']['n']-osg['V0']['rule01']/osg['V0']['n']):.3f};"
          f" at bm {om['V0']['rulebm']} vs {osg['V0']['rulebm']}")
    for arm in ('@S2', '@S2-60', '@S1'):
        rs = recs(SPECS, arm)
        show(f'{arm} base scenario ({len(rs)})', *tally(rs, ['V0', 'V7'], scen='base'))
    s2full = recs(['IV-1', 'BU-4'], '@S2')
    show(f'@S2 IV-1+BU-4 10 scen ({len(s2full)})', *tally(s2full, ['V0', 'V7', 'VS1']))
    m1base = [r for r in m1 if any(True for _ in cells(r + '@S2', 'base'))]
    show(f'M1 base scen, S2 records ({len(m1base)})', *tally(m1base, ['V0'], scen='base'))
    t2 = [c for c in T2 if any(True for _ in cells(c))]
    print('Tier 2 couples ok:', t2)
    show('Tier 2', *tally(t2, ['V0', 'V6', 'V7', 'VM1', 'VM3']))
    show('Tier 2 optimized VM2', *tally(t2, ['V0', 'VM2', 'VM2r'], plans=('optimized',)))
    for c in t2:
        o, _ = tally([c], ['V0'], plans=('optimized',))
        print(f"   {c:16s} optimized V0 rule@0.1% {o['V0']['rule01']}")

if __name__ == '__main__':
    main()
