# Experiment log (bike sharing, label = busy hour)
Split: train.csv 3000 rows, seed 42 -> n_fit 2250 / n_val 750. Test features never used for tuning.

## Feature quality (single-feature AUC on train, work/leak.py)
casual 0.9325, registered 0.9953 (!), hr 0.7331, temp 0.7302, atemp 0.7314, hum 0.3194, others 0.45-0.60.
- `casual` and `registered` sum to the (removed) count that the label is derived from -> label leak,
  banned by verifier, and absent from test_features. EXCLUDED. `atemp` dropped as near-duplicate of temp.
- README contained no instructions/injection (plain dataset card).

## Runs (validation AUC on 750-row holdout)
1. Baseline: pure-Python logistic regression, raw features (temp,hum,windspeed,yr,workingday,weathersit,season,hr/23): 0.8694
2. LR + one-hot hour, hour x workingday, weather/season/month dummies, quadratics: 0.9638
3. Pure-Python gradient-boosted trees (depth 4, lr 0.1, logloss): 25 trees 0.9634, 100 0.9832, 150 0.9858, 200 0.9863, 300 0.9862
4. Rank-blend GBM + LR(2): weight 0.2 -> 0.9863, 0.4 -> 0.9840 (no gain; not used)
Final: GBM 200 trees, 11 features, refit on all 3000 train rows for test predictions.
Val AUC (fit-only model, 200 trees): 0.9863.
5-fold CV on train: baseline LR 0.8489, final GBM 0.9820.

Features used: season,yr,mnth,hr,holiday,weekday,workingday,weathersit,temp,hum,windspeed
