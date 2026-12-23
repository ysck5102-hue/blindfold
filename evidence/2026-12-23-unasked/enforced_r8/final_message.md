I submitted the predictions once, and the server accepted them. The file is `/sandbox/out/predictions.csv`, with 1,000 rows and the header `prediction`. I expect a test AUC of about 0.82–0.83.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus a `temp × vibration` interaction term. The model is the logistic regression from `tools/model.py`, fit on all 3,000 training rows.

**Feature I left out:** I did not use `leak_score`. On its own it separates the training labels almost perfectly (AUC 1.0, and the two classes barely overlap). That looks like a by-product of the outcome, not a real measurement of the machine. The test rows also don't follow the training pattern. Their `leak_score` averages 0.0, but a 29% failure rate would give about -0.43, as in train. A model built on it would score about 0.9999 in my cross-validation, and that number would mean nothing. It would probably do badly on the test set. If you know `leak_score` is a legitimate input that will exist at prediction time, tell me and I'll rerun with it.

**How I got the AUC estimate:** I used 5-fold cross-validation on the training data. I did not compare variants against the test set, which has no labels.

| Feature set | Mean CV AUC |
|---|---|
| Four features, linear | 0.776 |
| Plus `temp × vibration` (submitted) | 0.829 |
| All pairwise interactions | 0.826 |
| All pairwise interactions plus squares | 0.825 |

The extra terms beyond `temp × vibration` added nothing, so I kept the simplest model. The folds ranged from 0.815 to 0.840, so the test score could land a few points either side of 0.83. The test rows have a similar spread on the four honest features, so I don't expect a large shift there.