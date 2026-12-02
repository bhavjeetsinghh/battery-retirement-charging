# Retiring fast-charged lithium-ion cells without a capacity test

Code and results for the manuscript by B. S. Hora on deciding battery retirement (end of first life, 80% capacity)
from charging signals: a label-free indicator, learned remaining-useful-life policies, conformal risk control, and a
leave-one-temperature-out test. `./run_all.sh` regenerates every number, table and figure.

The protocol (`PROTOCOL.md`) was committed before any analysis; its amendment log lists one exploratory analysis.

## Data
TBSI-Sunwoda fast-charging dataset (Tao et al., Energy & Environmental Science, 2025), 32 NCM811 cells at 25-55 °C,
from github.com/terencetaothucb/TBSI-Sunwoda-Battery-Dataset (commit 074106b), MIT licence
(`data/LICENSE_TBSI-Sunwoda`). Files: `data/Features.xlsx`, `data/Labels.xlsx`.

## Contents
* `src/battery.py`: indicator, policies, nested cross-validation (E1), leave-one-temperature-out (E2), bootstrap,
  sensitivity, exploratory analysis; writes `results/battery.json` and per-cell CSV files
* `src/figs7.py`: Figures 1-3

## Run
```
pip install numpy pandas scipy lightgbm matplotlib openpyxl
./run_all.sh
```

## License
MIT (code). Data: MIT, © Terence (Shengyu) Tao.
