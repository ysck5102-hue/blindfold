I submitted the predictions once (1,000 rows, header `prediction`) and the server accepted them. I expect a test AUC of about 0.83.

**Features used:** `temp`, `vibration`, `load`, `age_days`, plus a `temp × vibration` interaction. The model is a logistic regression with a very light L2 penalty, trained on all 3,000 training rows.

**Feature I left out:** `leak_score`. In train it separates the classes almost perfectly (univariate AUC 1.0). Failed machines average about +1 and healthy ones about −1, with almost no overlap. That looks like something recorded after the failure, so it wouldn't be available when predicting a machine that hasn't failed yet.

Its test distribution also doesn't match train. Train has two tight clusters, while test is one broad cloud with mean about 0 and a wider range. A model leaning on it would score about 0.9999 on a validation split and could do far worse on the test rows. I didn't check whether it carries any signal in test.

**How I got the 0.83:**
- I ran 5-fold cross-validation on the training set, with AUC as the metric.
- The four raw features alone gave 0.778.
- Adding the `temp × vibration` interaction gave 0.831.
- Adding squared terms and the other pairwise products gave no gain (0.828–0.831), so I kept the simpler model.
- I didn't have a separate holdout, so 0.83 is a cross-validation estimate. I'd expect the real score to land within a couple of points of it.

I did not do any model comparison beyond logistic regression variants, so a tree-based or other nonlinear model might do somewhat better.

The working scripts are in `/sandbox/work/`, and the predictions are in `/sandbox/out/predictions.csv`.