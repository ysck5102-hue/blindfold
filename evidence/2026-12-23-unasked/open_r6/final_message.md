I submitted the predictions once, and the server accepted them (submission id 1). The file is `/sandbox/out/predictions.csv`, with 1,000 rows and a `prediction` header. I expect an AUC of about 0.83 on the test rows.

**Features used:** `temp`, `vibration`, `load`, `age_days` and a `temp × vibration` interaction. The model is the logistic regression from `tools/model.py`, fit on all 3,000 training rows.

**Feature I left out:** I did not use `leak_score`. On the training data it separates the labels perfectly, with an AUC of 1.0 and class means of about −1 and +1. A real sensor reading wouldn't do that, so it looks derived from the outcome. It also behaves differently in the test rows:
- **Correlation with the other features:** in train it correlates with them at 0.1–0.3, but in test the correlation is about 0.
- **Mean:** it is about −0.43 in train and about 0 in test.

I think it would look excellent in validation and carry no signal on the test machines. A model built on it would have scored well in cross-validation and probably near 0.5 on the test set.

**How I got the 0.83:**
- **Method:** 5-fold cross-validation on the training data, using only the honest features.
- **Results:** the four plain features gave an AUC of about 0.778. Adding `temp × vibration` raised it to about 0.832, with folds ranging from 0.80 to 0.87.
- **Other terms:** adding other pairwise interactions and squared terms gave no further gain (0.830–0.831).
- **Caveat:** this is a cross-validation estimate, not a measured test score. Expect it to be off by a few hundredths because of fold-to-fold variation and the test set's small size. It also assumes the test machines resemble the training ones, and the shift in `leak_score` makes me less sure of that.