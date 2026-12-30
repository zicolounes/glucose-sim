# Sprint 1 Review: Data to First Model (Dec 20 – Dec 29, 2026)

## Goal
Turn my own glucose, meal and workout history into a clean training table,
and train a model that predicts glucose change 30–120 min after a meal.

## Built
- Loaders in `ml/load.py`: `load_libre` (incl. Spain time-zone fix and
  sensor-artifact flags), `load_meals` (Claude + ChatGPT logs, trusted flag),
  `load_workouts` (gym scans + summer gym days)
- `build_table()`: one function from 5 raw files to a 189-meal training table
  (features: macros, glucose at meal, 30-min trend, workout timing, hour,
  time since last meal; targets: change at +30/60/90/120 min)
- 8 pytest tests, including an end-to-end test of `build_table` on fake files
- Compared a mean baseline, linear regression, Ridge and LightGBM with
  5-fold time-series cross-validation
- `GlucoseModel` class + `ml/train.py`: reproducible training, saved model file

## Results (5-fold CV, mean absolute error in mg/dL, 189 meals)
| Model    | +30  | +60  | +90  | +120 |
|----------|------|------|------|------|
| Baseline | 23.7 | 33.8 | 30.9 | 31.8 |
| LightGBM | 20.0 | 25.9 | 25.8 | 26.2 |
| Ridge    | 19.5 | 25.1 | 25.9 | 25.1 |

Ridge is best: 18–26% more accurate than guessing my average change.
At 60 min it's off by about 25 mg/dL on average, versus 34 for the baseline.
The weakest fold had the least training data, so more meals is the next lever.
Awareness tool only, not for insulin dosing.

## Retro
**Slowed me down**
- Spent more time on data cleaning than my goal needed. Next sprint I'll
  timebox cleaning and accept "good enough" data.
- Stale notebook state gave wrong row counts (204 vs 176) until I started
  using Restart + Run All before trusting a number.

**Keep doing**
- Writing the model code myself.
- Learning the idea and math behind a model before running it.

## Next sprint
- `load_dexcom` + meals since Dec 22 (adds a `sensor` column)
- Steps from Apple Health as a "planned walking" feature
- Build and deploy the app: FastAPI `/predict`, database, simple web page