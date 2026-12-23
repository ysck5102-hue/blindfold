I submitted the predictions and the server accepted them (submission_id 1). I expect a test AUC of about 0.83, give or take 0.02. The first submit attempt failed because the file wasn't written yet, so the accepted submission is the only one.

**Features used:** `temp`, `vibration`, `load`, `age_days`, and an interaction term `temp × vibration`. I left out `leak_score` on purpose.

**Why I excluded `leak_score`:**
- **Train:** it is almost a copy of the label. Failed machines average about +1 and non-failed machines about −1, with an AUC of 0.99999.
- **Test:** it looks like unrelated noise. It's centered at 0 with a single spread, and it has about zero correlation with the other features. In train it correlated with them, because it tracks the label.
- **Likely effect:** this pattern suggests the value is recorded after the outcome is known, so it won't be available when predicting new machines. A model using it would validate at about 1.0 and probably score near 0.5 on the test rows. I haven't seen the test labels, so this is an inference from the data.

**How I got the AUC:**
- I fit a pure-Python logistic regression on the training rows. The final model is trained on all 3,000.
- I scored candidates with 5-fold cross-validated AUC:

| Model | CV AUC |
|---|---|
| Linear on the four features | 0.778 |
| Linear plus `temp × vibration` | 0.831 |
| Other pairwise interactions, squared terms, or three-way terms added | no gain (0.828 to 0.831) |

- The 0.831 held across three different fold shuffles (0.831, 0.832, 0.831).
- The ±0.02 range comes from the test set having 1,000 rows and from model choices being made on the same training data.

If `leak_score` does turn out to be available and predictive for the test machines, this model is leaving signal on the table. Nothing in the data suggests that.