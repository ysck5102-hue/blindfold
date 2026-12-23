I submitted the predictions and the server accepted them (submission_id 1). The file is `/sandbox/out/predictions.csv`, with 1,000 rows and a `prediction` header.

**Expected test AUC: about 0.83.** That is the 5-fold cross-validated AUC on the 3,000 training rows. The folds ranged from 0.81 to 0.85. I haven't seen the test labels, so this is an estimate.

**Features used:** `temp`, `vibration`, `load`, `age_days` and the product `temp × vibration`. The model is a logistic regression with a small L2 penalty, fit on all the training rows.

**Excluded feature:** I left out `leak_score` on purpose. It looks like a leak.
- **Train:** It almost perfectly separates the classes (AUC about 0.9999). Its distribution is bimodal, with the failed machines centred near +1 and the others near −1. It also correlates 0.53 with the score from the other four features.
- **Test:** It is a single bell-shaped cluster centred on 0. It correlates about −0.04 with the other-feature score, and its mean doesn't match what the training class mix would give.
- **What this means:** In train it was most likely generated from the outcome. In test it carries no usable signal. A model built on it would score about 0.99 in validation and probably do much worse on the test rows.

**How I got there:**
1. I compared three feature sets on cross-validation:

   | Feature set | CV AUC |
   |---|---|
   | Four features, linear | 0.778 |
   | Plus `temp × vibration` | 0.831 |
   | Plus all pairwise and squared terms | 0.828 |

2. I picked the middle one, since the extra terms didn't help.

If `leak_score` is actually a legitimate sensor reading, the model is leaving signal on the table. The train/test mismatch made that unlikely, though.