"""Paper 7: retiring fast-charged Li-ion cells from charging signals (see ../PROTOCOL.md).
usage: python battery.py DATA_DIR RESULTS_DIR"""
import sys, json, math, re, numpy as np, pandas as pd, lightgbm as lgb
from scipy.stats import beta as Beta, spearmanr

DATA, RES = sys.argv[1], sys.argv[2]
EOL_CAP, START, K, CAPRUL, SEED = 0.88, 101, 3, 400, 0
LGBP = dict(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=50, subsample=0.8, subsample_freq=1,
            colsample_bytree=0.8, random_state=SEED, verbose=-1, n_jobs=2)
TEMPS = [25, 35, 45, 55]


# ---------------- data
def load():
    F = pd.read_excel(f'{DATA}/Features.xlsx', sheet_name=None); Lb = pd.read_excel(f'{DATA}/Labels.xlsx', sheet_name=None)
    cells = []
    for name in F:
        f = F[name].copy(); f.columns = [c.strip() for c in f.columns]
        cap = Lb[name].iloc[:, 0].values.astype(float)
        temp = int(re.search(r'T(\d+)', name).group(1)); T = int(np.argmax(cap < EOL_CAP)) + 1
        X = f.drop(columns=['T']).values.astype(float)
        cells.append(dict(name=name, temp=temp, T=T, cap=cap, X=X, cyc=np.arange(1, len(cap) + 1)))
    return cells, [c for c in F[list(F)[0]].columns.str.strip() if c != 'T']


CELLS, FN = load()
NF = len(FN)


def roll(v, w):
    c = np.cumsum(np.vstack([np.zeros((1, v.shape[1])), v]), 0); i = np.arange(1, len(v) + 1)
    return c[i] - c[np.maximum(i - w, 0)]


def feats(cell):
    """causal features for every cycle of a cell (value, mean10, mean50, slope50, temperature, cycle)"""
    z = cell['X']; n = len(z); i = np.arange(n, dtype=float)[:, None]
    m10 = roll(z, 10) / np.minimum(np.arange(1, n + 1), 10)[:, None]
    m = np.minimum(np.arange(1, n + 1), 50)[:, None].astype(float)
    Sy = roll(z, 50); Sjy = roll(z * i, 50); a = i - m + 1; Sxx = m * (m ** 2 - 1) / 12.0
    sl = np.where(m > 1, (Sjy - (a + i) / 2 * Sy) / np.where(Sxx > 0, Sxx, 1), 0.0)
    return np.hstack([z, m10, Sy / m, sl, np.full((n, 1), cell['temp']), cell['cyc'][:, None]])


for c in CELLS:
    c['F'] = feats(c)
    c['rul'] = np.minimum(c['T'] - c['cyc'], CAPRUL).astype(float)
    # label-free indicator D
    base = c['X'][10:100]; mu, sd = base.mean(0), base.std(0, ddof=1); ok = sd > 0
    zz = (c['X'][:, ok] - mu[ok]) / sd[ok]; c['zz'] = zz; c['ok'] = ok
    c['D'] = np.sqrt(np.mean(zz ** 2, 1))


def train_rows(cells):
    X = np.vstack([c['F'][:c['T']] for c in cells]); y = np.concatenate([c['rul'][:c['T']] for c in cells]); return X, y


def fit_pred(model, tr, te):
    X, y = train_rows(tr)
    kw = dict(objective='quantile', alpha=0.1) if model == 'Q' else {}
    m = lgb.LGBMRegressor(**LGBP, **kw).fit(X, y)
    return {c['name']: m.predict(c['F'][:c['T']]) for c in te}


def strat_folds(cells, k, seed=SEED):
    rng = np.random.default_rng(seed); order = []
    for t in TEMPS:
        g = [c['name'] for c in cells if c['temp'] == t]; rng.shuffle(g); order += g
    return [set(order[i::k]) for i in range(k)]


def oof(model, cells, k=4):
    p = {}
    for fo in strat_folds(cells, k):
        p.update(fit_pred(model, [c for c in cells if c['name'] not in fo], [c for c in cells if c['name'] in fo]))
    return p


# ---------------- policies
def first_persist(cond, cyc):
    cond = cond & (cyc >= START); run = np.convolve(cond.astype(int), np.ones(K, int))[:len(cond)] >= K
    i = np.where(run)[0]; return float(cyc[i[0]]) if len(i) else None


def outcome(T, t, L, Cp, Cf):
    if t is None or T <= t + L: return Cf, float(T), True
    return Cp, float(t + L), False


def rate(o): return 1000.0 * sum(x[0] for x in o) / sum(x[1] for x in o)


def trig(c, pol, par, pred=None):
    cyc = c['cyc'][:c['T']]
    if pol == 'CAP': return first_persist(c['cap'][:c['T']] <= par, cyc)
    if pol == 'ALARM': return first_persist(c['D'][:c['T']] >= par, cyc)
    if pol == 'RUL': return first_persist(pred <= par, cyc)


def tune(cells, pol, grid, L, Cp, Cf, preds=None):
    best = None
    for g in grid:
        r = rate([outcome(c['T'], trig(c, pol, g, preds[c['name']] if preds else None), L, Cp, Cf) for c in cells])
        if best is None or r < best[1] - 1e-12: best = (g, r)
    return best[0]


def crc(cells, preds, alpha, L, Cp, Cf, grid=range(1, 301)):
    n = len(cells)
    for tau in grid:
        F = np.mean([outcome(c['T'], trig(c, 'RUL', tau, preds[c['name']]), L, Cp, Cf)[2] for c in cells])
        if (n * F + 1) / (n + 1) <= alpha: return tau
    return grid[-1]


CAPG = [round(0.880 + 0.002 * i, 3) for i in range(36)]
ALG = [2, 3, 4, 6, 8, 12, 16, 24, 32]


def evaluate(tr, te, P_tr_inner, P_te, L=20, Cp=1.0, Cf=6.0, tag=''):
    """tr/te: cell lists; P_tr_inner[m]: inner OOF predictions on tr; P_te[m]: predictions on te."""
    ch = {'AGE': tune(tr, None, [], L, Cp, Cf) if False else None}
    best = None
    for TA in range(101, 1101):
        r = rate([outcome(c['T'], TA - L, L, Cp, Cf) for c in tr])
        if best is None or r < best[1] - 1e-12: best = (TA, r)
    ch['AGE'] = best[0]
    ch['CAP'] = tune(tr, 'CAP', CAPG, L, Cp, Cf); ch['ALARM-T'] = tune(tr, 'ALARM', ALG, L, Cp, Cf)
    for m in ('G', 'Q'): ch['RUL-' + m] = tune(tr, 'RUL', range(1, 301), L, Cp, Cf, P_tr_inner[m])
    ch['CRC-G'] = crc(tr, P_tr_inner['G'], 0.10, L, Cp, Cf)
    rows = []
    for c in te:
        t = {'RTE': None, 'ORACLE': c['T'] - L - 1, 'AGE': ch['AGE'] - L, 'CAP': trig(c, 'CAP', ch['CAP']),
             'ALARM': trig(c, 'ALARM', 3.0), 'ALARM-T': trig(c, 'ALARM', ch['ALARM-T']),
             'RUL-G': trig(c, 'RUL', ch['RUL-G'], P_te['G'][c['name']]), 'RUL-Q': trig(c, 'RUL', ch['RUL-Q'], P_te['Q'][c['name']]),
             'CRC-G': trig(c, 'RUL', ch['CRC-G'], P_te['G'][c['name']])}
        for p, tt in t.items():
            o = outcome(c['T'], tt, L, Cp, Cf)
            rows.append(dict(tag=tag, cell=c['name'], temp=c['temp'], policy=p, T=c['T'], trigger=tt, cost=o[0], length=o[1],
                             failed=o[2], param=ch.get(p if p != 'ALARM' else '', None) if p not in ('ALARM',) else 3.0))
    return rows


def cp_ci(k, n):
    return [0.0 if k == 0 else float(Beta.ppf(0.025, k, n - k + 1)), 1.0 if k == n else float(Beta.ppf(0.975, k + 1, n - k))]


def summary(df):
    out = {}; g0 = {p: g for p, g in df.groupby('policy')}
    r = {p: rate(list(zip(g.cost, g.length))) for p, g in g0.items()}
    for p, g in g0.items():
        prev = g[~g.failed]; k = int(g.failed.sum())
        out[p] = dict(cost_rate=r[p], failures=k, n=len(g), fail_ci=cp_ci(k, len(g)),
                      wasted_mean=float((prev['T'] - prev.length).mean()) if len(prev) else None,
                      gap_closed=float((r['RTE'] - r[p]) / (r['RTE'] - r['ORACLE'])),
                      by_temp={int(t): dict(cost_rate=rate(list(zip(h.cost, h.length))), failures=int(h.failed.sum()), n=len(h))
                               for t, h in g.groupby('temp')},
                      params=sorted(set(map(str, g.param.dropna().tolist()))))
    return out


# ---------------- E1: within temperatures (8-fold stratified CV)
R = {}
byname = {c['name']: c for c in CELLS}
E1 = {'pred': {}, 'inner': []}
outer = strat_folds(CELLS, 8)
PRED = {m: {} for m in ('G', 'Q')}; INNER = []
for k, fo in enumerate(outer):
    tr = [c for c in CELLS if c['name'] not in fo]; te = [c for c in CELLS if c['name'] in fo]
    inner = {m: oof(m, tr) for m in ('G', 'Q')}; pte = {m: fit_pred(m, tr, te) for m in ('G', 'Q')}
    for m in ('G', 'Q'): PRED[m].update(pte[m])
    INNER.append((tr, te, inner, pte))
    print('E1 fold', k, flush=True)


def run_e1(**kw):
    rows = []
    for k, (tr, te, inner, pte) in enumerate(INNER): rows += evaluate(tr, te, inner, pte, tag=f'E1/{k}', **kw)
    return pd.DataFrame(rows)


df1 = run_e1(); df1.to_csv(f'{RES}/per_cell_E1.csv', index=False); R['E1'] = summary(df1)
# accuracy
acc = {}
for m in ('G', 'Q'):
    e = np.concatenate([PRED[m][c['name']][c['rul'][:c['T']] < CAPRUL] - c['rul'][:c['T']][c['rul'][:c['T']] < CAPRUL] for c in CELLS])
    e2 = np.concatenate([PRED[m][c['name']][100:c['T']] - c['rul'][100:c['T']] for c in CELLS])
    acc[m] = dict(rmse_rul_lt400=float(np.sqrt(np.mean(e ** 2))), bias_rul_lt400=float(np.mean(e)), rmse_from101=float(np.sqrt(np.mean(e2 ** 2))))
R['accuracy_E1'] = acc

# bootstrap
piv = {p: g.sort_values('cell') for p, g in df1.groupby('policy')}
strata = [np.where(piv['RTE'].temp.values == t)[0] for t in TEMPS]
PAIRS = [('ALARM', 'CAP'), ('ALARM', 'RUL-Q'), ('RUL-G', 'RUL-Q'), ('CRC-G', 'RUL-G'), ('ALARM', 'AGE'), ('RUL-Q', 'CAP')]
rng = np.random.default_rng(SEED); B = {f'{a} - {b}': [] for a, b in PAIRS}
C = {p: v.cost.values for p, v in piv.items()}; Lg = {p: v.length.values for p, v in piv.items()}
for _ in range(2000):
    ix = np.concatenate([rng.choice(s, len(s)) for s in strata])
    for a, b in PAIRS: B[f'{a} - {b}'].append(1000 * (C[a][ix].sum() / Lg[a][ix].sum() - C[b][ix].sum() / Lg[b][ix].sum()))
R['bootstrap_E1'] = {k: dict(diff=float(1000 * (C[a].sum() / Lg[a].sum() - C[b].sum() / Lg[b].sum())),
                             ci=[float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]) for (a, b), (k, v) in zip(PAIRS, B.items())}
# sensitivity
R['sensitivity_E1'] = {lab: summary(run_e1(**kw)) for lab, kw in
                       [('L10', dict(L=10)), ('L40', dict(L=40)), ('Cf3', dict(Cf=3.0)), ('Cf20', dict(Cf=20.0))]}

# ---------------- E2: leave one temperature out
rows2 = []
for t in TEMPS:
    tr = [c for c in CELLS if c['temp'] != t]; te = [c for c in CELLS if c['temp'] == t]
    inner = {m: oof(m, tr) for m in ('G', 'Q')}; pte = {m: fit_pred(m, tr, te) for m in ('G', 'Q')}
    rows2 += evaluate(tr, te, inner, pte, tag=f'E2/{t}')
    print('E2', t, flush=True)
df2 = pd.DataFrame(rows2); df2.to_csv(f'{RES}/per_cell_E2.csv', index=False); R['E2'] = summary(df2)

# ---------------- indicator description
al = df1[df1.policy == 'ALARM']
lead = (al['T'] - al.trigger).dropna()
R['indicator'] = dict(alarm_lead_median=float(lead.median()), alarm_lead_min=float(lead.min()), alarm_lead_max=float(lead.max()),
                      alarm_no_trigger=int(al.trigger.isna().sum()),
                      D_at_EOL={c['name']: float(c['D'][c['T'] - 1]) for c in CELLS},
                      spearman_DEOL_temp=list(map(float, spearmanr([c['D'][c['T'] - 1] for c in CELLS], [c['temp'] for c in CELLS]))),
                      D_baseline_p99=float(np.percentile(np.concatenate([c['D'][10:100] for c in CELLS]), 99)))
GROUPS = {'U': r'^U\d', 'Q': r'^Q\d', 'Vg': r'^(Vg\d|RVg)', 'RL': r'^RL\d', 'RO': r'^RO\d', 'relax': r'^(VC89|VD9|tVD9|ReVC|ReVD|tReVD)$'}
sh = {g: [] for g in GROUPS}
for c in CELLS:
    names = np.array(FN)[c['ok']]; q = c['zz'][c['T'] - 10:c['T']] ** 2; q = q.mean(0); q = q / q.sum()
    for g, rx in GROUPS.items(): sh[g].append(float(q[[bool(re.match(rx, n)) for n in names]].sum()))
R['indicator']['group_share_at_EOL'] = {g: float(np.mean(v)) for g, v in sh.items()}

# ---------------- EXPLORATORY (amendment 1, not in the original protocol): baseline after the cycle-100 protocol step
for c in CELLS:
    base = c['X'][110:200]; mu, sd = base.mean(0), base.std(0, ddof=1); ok = sd > 0
    c['D2'] = np.sqrt(np.mean(((c['X'][:, ok] - mu[ok]) / sd[ok]) ** 2, 1))


def trig2(c, thr):
    cyc = c['cyc'][:c['T']]; cond = (c['D2'][:c['T']] >= thr) & (cyc >= 201)
    run = np.convolve(cond.astype(int), np.ones(K, int))[:len(cond)] >= K; i = np.where(run)[0]
    return float(cyc[i[0]]) if len(i) else None


ex = {}
for lab, folds_ in (('E1', [(tr, te) for tr, te, _, _ in INNER]),
                    ('E2', [([c for c in CELLS if c['temp'] != t], [c for c in CELLS if c['temp'] == t]) for t in TEMPS])):
    rows = []
    for tr, te in folds_:
        thr_t = min(ALG, key=lambda g: rate([outcome(c['T'], trig2(c, g), 20, 1.0, 6.0) for c in tr]))
        for c in te:
            for p, thr in (('ALARM2', 3.0), ('ALARM2-T', thr_t)):
                o = outcome(c['T'], trig2(c, thr), 20, 1.0, 6.0)
                rows.append(dict(cell=c['name'], temp=c['temp'], policy=p, T=c['T'], trigger=trig2(c, thr), cost=o[0], length=o[1], failed=o[2], param=thr))
    d = pd.DataFrame(rows); base_rows = (df1 if lab == 'E1' else df2); base_rows = base_rows[base_rows.policy.isin(['RTE', 'ORACLE'])]
    ex[lab] = {k: v for k, v in summary(pd.concat([d, base_rows])).items() if k.startswith('ALARM2')}
ex['D2_baseline_p99'] = float(np.percentile(np.concatenate([c['D2'][110:200] for c in CELLS]), 99))
R['exploratory_baseline_after_step'] = ex
print('EXPL', {l: {p: (round(v['cost_rate'], 3), v['failures'], round(v['gap_closed'], 3), v['wasted_mean'] and round(v['wasted_mean'], 1), v['params']) for p, v in ex[l].items()} for l in ('E1', 'E2')}, ex['D2_baseline_p99'])
R['cells'] = {c['name']: dict(temp=c['temp'], T=c['T']) for c in CELLS}
json.dump(R, open(f'{RES}/battery.json', 'w'), indent=1, default=float)
np.savez_compressed(f'{RES}/predictions_E1.npz', **{f'{m}_{k}': v for m in PRED for k, v in PRED[m].items()})

print('ACC', {m: {k: round(v, 1) for k, v in a.items()} for m, a in acc.items()})
for e in ('E1', 'E2'):
    print(e, {p: (round(v['cost_rate'], 3), v['failures'], round(v['gap_closed'], 3), v['wasted_mean'] and round(v['wasted_mean'], 1)) for p, v in R[e].items()})
print('BOOT', {k: (round(v['diff'], 3), [round(x, 3) for x in v['ci']]) for k, v in R['bootstrap_E1'].items()})
print('IND', {k: v for k, v in R['indicator'].items() if k != 'D_at_EOL'})
for e in ('E2',):
    for p in ('CAP', 'ALARM', 'RUL-G', 'RUL-Q', 'CRC-G', 'AGE'):
        print(e, p, {t: (v['failures'], v['n'], round(v['cost_rate'], 2)) for t, v in R[e][p]['by_temp'].items()})
