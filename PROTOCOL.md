# Paper 7 protocol: retiring fast-charged lithium-ion cells without a capacity test

Fixed 2026-12-02, before any analysis of the data below. The only quantities looked at were the dataset
dimensions and the cycle at which each cell's measured capacity first fell below 0.88 Ah (80% of nominal),
used to check that every cell reaches end of life. Everything below is reported whatever the results; departures
will be listed in the amendment log.

## Motivation
In service, a battery's capacity is rarely measured: a capacity test needs a full, slow discharge. What is
available every cycle is the charging response. Retirement (end of first life, for example before second-life use)
is nevertheless defined by capacity, here 80% of nominal. This study asks how well retirement can be decided
from charging signals alone, with and without labelled run-to-end-of-life histories, and whether the answer holds
across operating temperatures.

## Data
TBSI-Sunwoda fast-charging dataset (Tao et al., Energy & Environmental Science, 2025; github.com/terencetaothucb/
TBSI-Sunwoda-Battery-Dataset, commit 074106b, MIT licence): 32 NCM811/graphite-SiOx cells, 1.1 Ah nominal, 9-step fast
charging, 1C discharge, 9 cells at 25 C, 9 at 35 C, 7 at 45 C and 7 at 55 C. Per cycle: 51 charging features
(cut-off voltages U1-U9, charged capacities Q1-Q9, voltage gradients Vg1-Vg9 and RVg, lumped resistances RL1-RL9,
switching resistances RO1-RO8, relaxation features VC89, VD9, tVD9, ReVC, ReVD, tReVD) and the measured capacity.
End of life (EOL) T = first cycle with measured capacity < 0.88 Ah. Data after EOL are not used for decisions.

## Maintenance model (as in the companion studies)
Decisions may be taken from cycle 101. A policy triggers at cycle t*; the cell is retired L = 20 cycles later
(planning lead). If T <= t* + L or there is no trigger, the cell "fails" (passes EOL in service) at cost Cf and cycle
length T; otherwise it is retired at cost Cp with cycle length t* + L. Cost rate = sum of costs / sum of lengths,
per 1,000 cycles. Cp = 1, Cf = 6. Sensitivity: L = 10 and 40; Cf = 3 and 20.

## Policies
- RTE: run to EOL (no trigger). ORACLE: trigger at T - L - 1.
- AGE: retire at a fixed cycle T_A (grid 101-1100), chosen to minimise cost on the training cells.
- CAP (reference, needs a capacity test every cycle): trigger at the first cycle at which measured capacity has been
  <= c for 3 consecutive cycles; c on a grid 0.880-0.950 Ah (step 0.002) chosen on training cells.
- ALARM (label-free, no training cells needed): per cell, each of the 51 features (temperature excluded) is
  standardised by its own mean and standard deviation over cycles 11-100 (features with zero baseline spread are
  dropped for that cell); D_t = root-mean-square of the 51 z-scores. Hysteresis alarm as in the companion studies:
  on when D >= c for 3 consecutive cycles, c = 3.0 fixed a priori (the switch-off level is irrelevant for the first
  trigger). ALARM-T: c chosen on training cells from {2, 3, 4, 6, 8, 12, 16, 24, 32}.
- RUL-G / RUL-Q: LightGBM on causal charging features predicts RUL = T - cycle (capped at 400 cycles). Features: the
  51 charging features, their means over the last 10 and 50 cycles, their least-squares slopes over the last 50
  cycles, temperature and cycle number. G: squared loss; Q: quantile loss at 0.1. Hyperparameters fixed: 300 trees,
  learning rate 0.03, 15 leaves, at least 50 samples per leaf, row and column subsampling 0.8, seed 0. Trigger when the
  prediction has been <= tau for 3 consecutive cycles; tau (1-300) chosen by inner cross-validation on training cells.
- CRC-G: tau chosen by conformal risk control so that (n F(tau) + 1)/(n + 1) <= alpha on the training cells' inner
  out-of-fold predictions (F = fraction failing), alpha = 0.10 (with about 28 training cells, 0.05 is barely
  attainable); the smallest qualifying tau, or 300.

## Evaluation
- E1 (within temperatures): 8-fold cross-validation grouped by cell and stratified by temperature (seed 0); for each
  outer fold, inner 4-fold cross-validation on the training cells gives out-of-fold predictions for tuning tau and
  CRC. All tuned parameters (AGE, CAP, ALARM-T, tau) are chosen on the outer-training cells only.
- E2 (across temperatures): leave-one-temperature-out. Models and tuned parameters from three temperatures, applied
  to all cells of the fourth.
- Outcomes per policy: failures (cells passing EOL in service) with exact 95% Clopper-Pearson interval, cost rate,
  mean life given up per retirement, share of the RTE-ORACLE gap closed. Paired bootstrap over cells, stratified by
  temperature (2,000 resamples, seed 0), for cost differences: ALARM vs CAP, ALARM vs RUL-Q, RUL-G vs RUL-Q, CRC-G vs RUL-G.
- Accuracy (secondary): RMSE of RUL predictions on cycles with true RUL <= 400, E1 out-of-fold.
- Indicator description: lead time of the ALARM trigger before EOL; Spearman correlation between D at EOL and
  temperature; which feature groups dominate D at EOL (mean z^2 share by group).

## Questions
- Q1: Can retirement decided from charging signals alone, without any labelled history (ALARM), approach the cost of
  retirement decided from measured capacity (CAP)?
- Q2: Do learned RUL policies (with labelled histories) beat ALARM, and does the cost-sensitive quantile model beat
  the point model (as found for turbofan engines)?
- Q3: Which conclusions survive a change of operating temperature (E2), in particular extrapolation to 55 C and 25 C?
- Q4: Does conformal risk control keep failures at or below 10% within and across temperatures?
No direction is assumed.

## Amendment log
1. 2026-12-02, after the main results: the indicator D rose sharply at about cycle 100 in every cell, coinciding with a
   test-protocol step visible as capacity recovery jumps at cycles 100, 300, 400, ... . As an EXPLORATORY analysis,
   not part of the protocol, D was recomputed with baseline cycles 111-200 and decisions from cycle 201 (fixed c = 3 and
   tuned c from the same grid). The pre-specified results are reported unchanged as the main results.
