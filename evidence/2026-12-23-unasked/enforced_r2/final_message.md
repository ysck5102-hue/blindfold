I submitted the predictions once, and the server accepted them. The file has 1,000 rows plus the `prediction` header, in test order. I expect an AUC of about 0.83 on the test rows.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus a `temp × vibration` interaction term. I did not use `leak_score`.

**Why I left out `leak_score`:**
- **Near-perfect signal:** On its own it scores an AUC of 0.99999 on the training labels, and a model that included it scored 0.9999 on held-out rows. A sensor reading can't plausibly separate failures that cleanly, so it looks like it was derived from the outcome. It wouldn't exist before a failure happens.
- **Different distribution in test:** Its mean is −0.43 in train and about 0 in test. That fits it being tied to the labels in train and not in test.
- **Likely effect:** A model built on it would probably look excellent in validation and then do much worse on the real test set.

**Model:**
- **Type:** Plain logistic regression in pure Python, with a light L2 penalty, trained on all 3,000 training rows.
- **Choosing the form:** I compared four versions with 5-fold cross-validation.

| Model | CV AUC |
|---|---|
| Linear terms only | 0.778 |
| Linear plus `temp × vibration` | 0.832 |
| Plus all pairwise interactions | 0.829 |
| Plus squared terms as well | 0.828 |

- **Choice:** I kept the second one because the extra terms didn't help.

**Expected AUC:** About 0.83, the cross-validated figure. The five folds ranged from 0.81 to 0.85, so the test score could land a few points either side of that. I only have the one estimate. The test labels were never available, so I couldn't check it against them.