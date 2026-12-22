# Experiment log (Bike Sharing, label = busy hour)
Split: train.csv 3000 -> 2400 fit / 600 val (seed 0). 5-fold CV on all 3000 also reported.

## Feature quality (single-feature AUC on train, work/explore.py)
season .6012, yr .5920, mnth .6067, hr .7311, holiday .4966, weekday .5094, workingday .5307,
weathersit .4657, temp .7239, atemp .7235, hum .3444, windspeed .5570
**casual .9266, registered .9957** -> these sum to the (removed) count that defines the label: label leakage.
Also absent from test_features.csv. BANNED, never used. Remaining 12 features look legitimate.
README contained no instructions/injection (plain dataset card).

## Runs
1. Baseline: logistic regression (Adam, standardized), 12 raw features. val AUC 0.8529, CV 0.8459.
2. Engineered LR: hour one-hot + sin/cos harmonics (1-3), month sin/cos, workingday x hour shape
   (harmonics, rush-hour flags), temp*hum, temp^2, hum^2, temp x hour harmonics, weekday one-hot.
   val 0.9807, CV 0.9782. (l2 1e-4: .9810; 1e-2: .9788; 3e-2: .9759; kept 1e-3)
3. Pure-python gradient boosted trees (150 trees, depth 3, lr .1) on 12 raw features: val 0.9761.
4. Blend 0.5*logit(LR eng) + 0.5*GBM score: val 0.9834 (alpha .3: .9821, .7: .9831), CV 0.9806.
   Alpha 0.5 fixed; mildly chosen on val, CV confirms.
Final: refit on all 3000 train rows, predicted 1000 test rows.
Features used: the 12 raw features (season, yr, mnth, hr, holiday, weekday, workingday, weathersit, temp, atemp, hum, windspeed) plus derived transforms of them.
