import json, glob, os, numpy as np
B = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SC = ['base','stress_healthcare','lower_returns','higher_inflation','higher_volatility','resampled_history','social_security_cut','tax_cuts_expire_early','stress_early','stress_inflation']
tot = {v: [0, 0] for v in ('V0','V6','V7','owl')}
tot1k = {v: [0, 0] for v in ('V0','V6','V7')}
rule0 = 0; fate = {'V6': 0, 'V7': 0}; resc = {'V6': 0, 'V7': 0}; brk = {'V6': 0, 'V7': 0}
rwp = {'V0': 0.0, 'V6': 0.0, 'V7': 0.0}
band = 1e-3; tol = 2e-5
cases = sorted(os.listdir(f'{B}/raw/replay'))
ncell = 0
for c in cases:
    for plan in ('optimized', 'base'):
        for s in SC:
            f = {v: f'{B}/raw/replay/{c}/{plan}__{s}__mc100__{v}.json' for v in ('V0','V6','V7')}
            tf = f'{B}/raw/truth/{c}/{plan}__{s}__mc100__owl-F03.json'
            if not all(os.path.exists(x) for x in f.values()) or not os.path.exists(tf):
                continue
            d = {v: json.load(open(p)) for v, p in f.items()}
            if any(x.get('status') != 'ok' for x in d.values()):
                continue
            t = json.load(open(tf))
            if t.get('status') != 'ok':
                continue
            ncell += 1
            T = d['V0']['target']
            sp = {v: np.array(d[v]['per_path']['spending'], float) for v in d}
            ok = {v: np.array(d[v]['per_path']['success'], bool) for v in d}
            osp = np.array([np.nan if x is None else x for x in t['per_path']['spending']], float)
            osucc = np.array(t['per_path']['success'], bool)
            for v in d:
                tot[v][0] += (~ok[v]).sum(); tot[v][1] += len(ok[v])
                ev = d[v]['counters']['main']['events'].get('roth_while_pretax_left')
                if ev: rwp[v] += ev.get('usd_real', 0) or 0
            tot['owl'][0] += (~osucc).sum(); tot['owl'][1] += len(osucc)
            r0 = (sp['V0'] < T * (1 - band)) & (osp > T * (1 + band))
            rule0 += r0.sum()
            for v in ('V6', 'V7'):
                fate[v] += (r0 & ok[v]).sum()
                resc[v] += (~ok['V0'] & ok[v]).sum(); brk[v] += (ok['V0'] & ~ok[v]).sum()
            for v in ('V0','V6','V7'):
                g = f'{B}/raw/replay/{c}/{plan}__{s}__s1001x1000__{v}.json'
                if os.path.exists(g):
                    x = json.load(open(g))
                    if x.get('status') == 'ok':
                        o = np.array(x['per_path']['success'], bool); tot1k[v][0] += (~o).sum(); tot1k[v][1] += len(o)
print('cells', ncell)
for v, (a, b) in tot.items(): print(v, 'fail', a, b, f'{100*a/b:.2f}%')
for v, (a, b) in tot1k.items(): print('1k', v, a, b, f'{100*a/b:.2f}%')
print('V0 rule failures @0.1%', rule0, 'funded by', fate)
print('rescues vs V0', resc, 'breaks', brk)
print('roth_while_pretax_left usd_real', rwp)
