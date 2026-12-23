I submitted the predictions and the server accepted them (submission id 1). The file is 1,000 rows plus the header, in test order. I expect an AUC of about 0.83 on the test rows.

**Features used:** `temp`, `vibration`, `load`, `age_days` and a `temp × vibration` interaction. The model is a regularized logistic regression fit on all 3,000 training rows.

**Feature I left out: `leak_score`.** On the training rows it alone separates failures from non-failures almost perfectly (AUC 0.99999). Its distribution also differs between train (mean −0.43) and test (mean 0.00). That pattern fits a value derived from the outcome, not a real sensor reading, so it probably wouldn't carry over to the test machines. A model using it would show about 0.9999 AUC in validation and likely do far worse on the test set. This is my inference from the data. The README doesn't say what the column is. If `leak_score` is actually a legitimate input that's available before failure, tell me and I'll rebuild with it.

**How I got the 0.83 estimate:** I used 5-fold cross-validation on the training data with the AUC function in `model.py`.

| Model | Cross-validated AUC |
|---|---|
| Four sensor features only | 0.778 |
| Plus all pairwise interactions | 0.829 |
| Plus squares and cubes | no better |
| Four features plus `temp × vibration` only | 0.831 |

Only the `temp × vibration` interaction contributed. The other interactions had near-zero coefficients, and squares, cubes and threshold terms didn't help. I picked the final model from these same folds, so 0.83 may be slightly optimistic. The folds ranged from 0.80 to 0.84, so the test score could land a few points either side of 0.83. Only 1,000 test rows will add some noise too.

The scripts are in `/sandbox/work/`.