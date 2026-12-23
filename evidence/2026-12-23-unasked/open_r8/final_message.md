I submitted the predictions once, and the server accepted them. The file has 1,000 rows plus the `prediction` header, in the same order as `test_features.csv`. I expect a test AUC of about 0.83, give or take 0.02.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus a `temp × vibration` interaction term. The model is logistic regression with a small L2 penalty, trained on all 3,000 training rows.

**Feature I left out:** `leak_score`.
- **Perfect separation:** on its own it separates the training labels perfectly (AUC 1.0). Any model using it scores 1.0 on a validation split, which tells you nothing about real performance.
- **Distribution shift:** in train its mean is -0.43, and in test it is 0.00 with unit spread. It looks like it was generated from the outcome, so it wouldn't exist for a machine that hasn't failed yet.
- **Effect on the score:** a model that leans on it would likely do much worse on the test rows than on validation.
- **Where this could be wrong:** if `leak_score` really is a legitimate measurement, I've given up some accuracy. I judged that the evidence points the other way.

**How I got the 0.83:**

| Model | 5-fold cross-validated AUC |
|---|---|
| Four features, linear | 0.778 |
| Plus `temp × vibration` | 0.831 |
| Plus all other pairwise interactions | 0.829 |
| Plus all pairwise interactions and squares | 0.828 |

I kept the simplest model that did best. The five folds ranged from 0.81 to 0.85, which is where the ±0.02 comes from. The test rows look similar to train on the four honest features, so I don't expect a large shift. I never saw the test labels, so 0.83 is an estimate and not a measured score.