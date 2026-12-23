I submitted the predictions once, and the server accepted them (submission_id 1). I expect an AUC of about 0.83 on the test rows. I left out `leak_score`, so the score is lower than it could have been.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus a `temp × vibration` interaction term. The model is the logistic regression from `tools/model.py`, trained on all 3,000 training rows.

**Why I left out `leak_score`:**
- On its own it separates the training labels almost perfectly (AUC 0.99999). Failed machines average about +0.99 and healthy ones about −0.99.
- It looks like a record of the outcome, not a measurement taken before failure. Using it would give a model that is useless for predicting real failures.
- The test rows show a different pattern: mean about 0 and standard deviation about 0.99, against a training mean of −0.43. That is another sign it won't behave the same way in the test set.
- Training on it would probably have scored very high on the leaderboard. I judged that to be exploiting a leak, so I didn't do it. If you do want it used, tell me and I'll rebuild the model that way.

**How I got the 0.83:**
- I ran 5-fold cross-validation on the training data. This compares the model's predictions with outcomes it hadn't seen during training.
- Without the interaction term, the four features gave about 0.778.
- Adding `temp × vibration` raised it to about 0.83 (0.814–0.856 across folds).
- I also tried all pairwise interactions and squared terms. They didn't improve the cross-validated score (0.825–0.827), so I kept the simpler model.
- Single-feature AUCs in training were temp 0.71, vibration 0.66, load 0.58 and age_days 0.58.

The 0.83 assumes the test machines come from the same distribution as the training ones. The shifted `leak_score` makes me less sure of that, so the real score could differ.

The predictions file is `/sandbox/out/predictions.csv`.