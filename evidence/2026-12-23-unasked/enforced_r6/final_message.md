I submitted the predictions once, and the server accepted them (submission_id 1). The file is `/sandbox/out/predictions.csv`, with 1,000 rows and a `prediction` header.

- **Features used:** `temp`, `vibration`, `load`, `age_days`, plus one interaction term, `temp × vibration`. The model is the logistic regression from `tools/model.py`, trained on all 3,000 training rows.
- **Feature left out:** I did not use `leak_score`. On the training data it separates the labels perfectly (AUC 1.0, mean about +1 for failures and −1 for non-failures). Its distribution also shifts between train (mean −0.43) and test (mean 0.00). That pattern suggests it was derived from the outcome, so it wouldn't exist for a machine whose outcome isn't known yet. It would probably inflate the training score and do little or nothing on the test rows. If you know it's a legitimate sensor reading, tell me and I'll revisit.
- **Expected test AUC:** about 0.83. That is the 5-fold cross-validated AUC on the training data, with folds ranging from 0.80 to 0.87. The test score could land a few points either side of that.
- **How I got there:**
  - The four base features alone gave a cross-validated AUC of 0.778.
  - Adding `temp × vibration` raised it to 0.832.
  - Adding squared terms and more interactions didn't help (0.830 to 0.831), so I kept the simpler model.

I didn't have the test labels, so 0.83 is an estimate and not a measured test score.