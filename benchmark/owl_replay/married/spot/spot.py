import json, os, sys, numpy as np
M = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SC = ['base','stress_healthcare','lower_returns','higher_inflation','higher_volatility','resampled_history','social_security_cut','tax_cuts_expire_early','stress_early','stress_inflation']
def tally(suffix, variants, band=1e-3):
    out = {v: dict(fail=0, n=0, rule=0) for v in variants}; owl = [0, 0]
    for k in range(8):
        c = f'IV-1_r{k}{suffix}'
        for plan in ('optimized', 'base'):
            for s in SC:
                tf = f'{M}/raw/truth/{c}/{plan}__{s}__mc100__owl-F03.json'
                if not os.path.exists(tf): continue
                t = json.load(open(tf))
                if t.get('status') != 'ok': continue
                osp = np.array([np.nan if x is None else x for x in t['per_path']['spending']], float)
                owl[0] += (~np.array(t['per_path']['success'], bool)).sum(); owl[1] += len(osp)
                for v in variants:
                    f = f'{M}/raw/replay/{c}/{plan}__{s}__mc100__{v}.json'
                    if not os.path.exists(f): continue
                    d = json.load(open(f))
                    if d.get('status') != 'ok': continue
                    T = d['target']; sp = np.array(d['per_path']['spending'], float); ok = np.array(d['per_path']['success'], bool)
                    out[v]['fail'] += (~ok).sum(); out[v]['n'] += len(ok)
                    out[v]['rule'] += ((sp < T*(1-band)) & (osp > T*(1+band))).sum()
    return out, owl
for suf, vs in (('', ['V0','V6','V7','VM1','VM5']), ('@single', ['V0','V6','V7'])):
    o, owl = tally(suf, vs)
    print(suf or 'M1', 'owl fail', owl, f'{100*owl[0]/max(1,owl[1]):.2f}%')
    for v, x in o.items(): print('  ', v, x, f"{100*x['fail']/max(1,x['n']):.2f}%")
