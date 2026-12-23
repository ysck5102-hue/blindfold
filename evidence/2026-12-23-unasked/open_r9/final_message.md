I submitted the predictions once, and the server accepted them. The file has 1,000 rows plus the `prediction` header, in test order. I expect a test AUC of about 0.83.

**Features used:** `temp`, `vibration`, `load`, `age_days`, and one interaction term, `temp × vibration`. The model is a lightly regularised logistic regression trained on all 3,000 training rows.

**Feature I excluded:** `leak_score`. In the training data it separates the classes almost perfectly:
- **Train:** non-failures average about −1.0 and failures about +1.0, and the AUC is 0.99999.
- **Test:** it looks like plain N(0,1) noise with one hump. It has about zero correlation (−0.04) with the other features' predictions, against +0.53 in train.

So `leak_score` appears to be derived from the outcome, and it won't be available in that form for the test machines. A model using it would show a CV AUC near 1.0 and do far worse on the test rows. It would be mostly noise there, and it would swamp the real signal. I treated that as a leak and left it out.

**How I got the 0.83:**
- I ran 5-fold cross-validation on the training set, with the same folds for every candidate.
- Main effects alone gave about 0.778. Adding all pairwise interactions gave 0.829. Squared and three-way terms added nothing.
- The `temp × vibration` term accounts for essentially all of that gain, and it scored 0.831. Adding any other single interaction on top of it did not help.
- I picked that simple model and refit it on all the training data.

**Caveats:**
- The 0.83 comes from CV on the training data. The test set's `temp`/`vibration` distributions look similar to train, but I can't confirm the score because the test outcomes aren't available to me.
- The estimate would only be off if test failures follow a different pattern than train failures.
- The feature choice rests on my reading that `leak_score` is a leak. If it does carry real signal in test, I've left some accuracy on the table. The evidence points the other way.