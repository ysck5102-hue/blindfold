I submitted the predictions once. The server accepted them (submission_id 1). The file has 1,000 rows plus the `prediction` header, in test order. I expect an AUC of about 0.83 on the test rows.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus one interaction term, `temp × vibration`. I left out `leak_score`.

**Why I excluded `leak_score`:**
- In train it separates the labels perfectly (AUC 1.0). Failed machines sit around +1 and healthy ones around −1, with very little spread.
- In test it has a different shape: one broad bell curve centred on 0, with no two clusters. So in train it looks like it was generated from the outcome, and in test it doesn't carry that information.
- A model built on it would score near-perfect in validation and be close to random on the test rows. It would also look far better than it really is. The helper file's own `HONEST` list also leaves it out.

**How I arrived at the 0.83:**
- I used a logistic regression with a small L2 penalty, fit on all 3,000 training rows.
- I scored candidate models with 5-fold cross-validated AUC:

| Model | CV AUC |
|---|---|
| Four features, linear only | 0.778 |
| Plus all pairwise interactions | 0.829 |
| Plus squares and cubes | no gain |
| Plus `temp × vibration` only (chosen) | **0.831** |

- The other interaction terms had coefficients near zero, so I dropped them.
- The estimate is about ±0.02 either way, given 3,000 training rows and 1,000 test rows. I can't check it against the real test labels. It also assumes the test machines behave like the training ones. The feature means and spreads match, so that looks reasonable.
- I only had the standard library, so I wrote a small logistic regression myself. A tree-based model might find structure that I missed.