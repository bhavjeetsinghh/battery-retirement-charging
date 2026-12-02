"""Figures 1-3 of paper 7.  usage: python figs7.py DATA RESULTS FIGURES"""
import sys, json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
FIGD = sys.argv[3]; sys.argv = sys.argv[:3]
src = open('battery.py').read().split('# ---------------- E1')[0]; exec(src)
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Liberation Serif', 'DejaVu Serif'], 'font.size': 9,
                     'axes.spines.top': False, 'axes.spines.right': False})
R = json.load(open(f'{RES}/battery.json'))
TC = {25: '#1f5fa8', 35: '#2e7d32', 45: '#e08e0b', 55: '#c0392b'}
out = {}

# Figure 1: capacity and indicator D
fig, ax = plt.subplots(1, 2, figsize=(6.8, 2.8))
for c in CELLS:
    n = c['T'] + 50
    ax[0].plot(c['cyc'][:n], c['cap'][:n], color=TC[c['temp']], lw=0.7, alpha=0.8)
    ax[1].plot(c['cyc'][:c['T']], c['D'][:c['T']], color=TC[c['temp']], lw=0.7, alpha=0.8)
ax[0].axhline(EOL_CAP, color='k', ls='--', lw=0.8); ax[0].text(20, EOL_CAP + 0.004, 'end of life (0.88 Ah)', fontsize=7.5)
ax[0].set_xlabel('Cycle'); ax[0].set_ylabel('Measured capacity (Ah)'); ax[0].set_title('(a) Capacity', fontsize=9)
ax[1].set_yscale('log'); ax[1].axhline(3.0, color='k', ls='--', lw=0.8); ax[1].axvspan(11, 100, color='0.9', zorder=0)
ax[1].text(14, 0.35, 'baseline', fontsize=7.5, color='0.35'); ax[1].text(700, 3.5, 'c = 3', fontsize=7.5)
ax[1].set_xlabel('Cycle (to end of life)'); ax[1].set_ylabel('Indicator D (log scale)'); ax[1].set_title('(b) Label-free indicator', fontsize=9)
for t, col in TC.items(): ax[0].plot([], [], color=col, label=f'{t} °C')
ax[0].legend(frameon=False, fontsize=7.5, loc='upper right')
fig.tight_layout(); fig.savefig(f'{FIGD}/Figure_1.pdf'); fig.savefig(f'{FIGD}/Figure_1.png', dpi=300); plt.close(fig)

# Figure 2: cost rate by policy, within (E1) and across temperatures (E2)
pols = ['AGE', 'ALARM-T', 'CAP', 'RUL-G', 'RUL-Q', 'CRC-G']
lab = {'AGE': 'Age', 'ALARM-T': 'Label-free\nalarm (tuned)', 'CAP': 'Capacity\ntest', 'RUL-G': 'RUL point', 'RUL-Q': 'RUL 0.1-\nquantile', 'CRC-G': 'Risk-\ncontrolled'}
fig, ax = plt.subplots(figsize=(6.0, 3.0)); x = np.arange(len(pols)); w = 0.38
for j, (e, col, nm) in enumerate((('E1', '#1f5fa8', 'within temperatures'), ('E2', '#e08e0b', 'unseen temperature'))):
    v = [R[e][p]['cost_rate'] for p in pols]; b = ax.bar(x + (j - 0.5) * w, v, w, color=col, label=nm)
    for xi, p, vi in zip(x, pols, v):
        ax.text(xi + (j - 0.5) * w, vi + 0.08, str(R[e][p]['failures']), ha='center', fontsize=7)
ax.axhline(R['E1']['RTE']['cost_rate'], color='k', lw=0.8, ls=':'); ax.text(5.6, R['E1']['RTE']['cost_rate'] + 0.1, 'run to end of life', ha='right', fontsize=7.5)
ax.axhline(R['E1']['ORACLE']['cost_rate'], color='k', lw=0.8); ax.text(5.6, R['E1']['ORACLE']['cost_rate'] - 0.35, 'perfect information', ha='right', fontsize=7.5)
ax.set_xticks(x); ax.set_xticklabels([lab[p] for p in pols], fontsize=7.5); ax.set_ylabel('Cost per 1,000 cycles'); ax.set_ylim(0, 8.6)
ax.legend(frameon=False, fontsize=7.5, loc='upper right', bbox_to_anchor=(1.0, 0.92))
fig.tight_layout(); fig.savefig(f'{FIGD}/Figure_2.pdf'); fig.savefig(f'{FIGD}/Figure_2.png', dpi=300); plt.close(fig)

# Figure 3: 25 C cells, point model trained within (E1) vs on 35-55 C only (E2)
P1 = dict(np.load(f'{RES}/predictions_E1.npz'))
tr = [c for c in CELLS if c['temp'] != 25]; te = [c for c in CELLS if c['temp'] == 25]
P2 = fit_pred('G', tr, te)
fig, ax = plt.subplots(figsize=(4.6, 3.0)); bias = []
for i, c in enumerate(te):
    life = c['T']; cyc = c['cyc'][:life]
    kw = dict(lw=0.7, alpha=0.8)
    ax.plot(cyc - life, P1[f'G_{c["name"]}'], color='#1f5fa8', label='trained with 25 °C cells' if i == 0 else None, **kw)
    ax.plot(cyc - life, P2[c['name']], color='#c0392b', label='trained on 35–55 °C only' if i == 0 else None, **kw)
    m = (life - cyc) <= 100; bias.append(float(np.mean(P2[c['name']][m] - c['rul'][:life][m])))
ax.plot([-400, 0], [400, 0], color='k', lw=1, ls='--', label='true RUL')
ax.set_xlim(-500, 0); ax.set_ylim(0, 420); ax.set_xlabel('Cycles relative to end of life'); ax.set_ylabel('Predicted RUL (cycles)')
ax.legend(frameon=False, fontsize=7.5, loc='upper right')
fig.tight_layout(); fig.savefig(f'{FIGD}/Figure_3.pdf'); fig.savefig(f'{FIGD}/Figure_3.png', dpi=300); plt.close(fig)
out['fig3_E2_25C_bias_last100'] = dict(mean=float(np.mean(bias)), min=float(np.min(bias)), max=float(np.max(bias)))
out['fig3_E2_25C_min_pred_before_EOL'] = {c['name']: float(P2[c['name']].min()) for c in te}
json.dump(out, open(f'{RES}/figures.json', 'w'), indent=1); print(out)
