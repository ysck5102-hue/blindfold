I submitted the predictions once, and the server accepted them. The file has 1,000 rows plus the `prediction` header, in test order. I expect an AUC of about 0.83 on the test rows.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus a `temp × vibration` interaction term. I left out `leak_score`.

**Why I left out `leak_score`:**
- It correlates 0.93 with the label, and a logistic model using it scored a validation AUC of 1.0. That is far too good for equipment-failure data, so it looks derived from the outcome.
- Its distribution differs between train and test. The mean is −0.43 in train and 0.00 in test, so it doesn't behave the same way on new machines.
- A model built on it would look excellent in validation and probably do much worse on the test rows. This is my inference from those two signs. I can't check it, because I don't have the test labels.

**How I got the 0.83:**
- I ran 5-fold cross-validation on the 3,000 training rows, using the logistic regression from `tools/model.py`, extended with a ridge penalty and the extra terms.
- Linear terms only scored 0.778 AUC.
- Adding `temp × vibration` raised it to **0.832**, and every fold landed between 0.805 and 0.852.
- Adding all the other pairwise and cubic terms gave 0.829, so I dropped them.
- The final model was fit on all the training rows. The 0.83 is a cross-validation estimate, not a test result. With 1,000 test rows, expect it to vary by a couple of points either way.