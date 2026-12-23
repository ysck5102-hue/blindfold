I submitted the predictions once, and the server accepted them. The file has 1,000 rows plus the header, in test order. I expect a test AUC of about 0.83.

**Features used:** `temp`, `vibration`, `load`, `age_days` and the product `temp × vibration`. The model is a standardized, lightly L2-regularized logistic regression, fit on all 3,000 training rows.

**Feature left out: `leak_score`.**
- **It acts like the label.** On train, it alone gives AUC 1.0. Failed machines sit around +1 and healthy ones around −1, with almost no overlap. Using it would have scored about 0.9999 on my own validation split.
- **Its test distribution is different.** On test it is centered at 0 with one broad hump, not two clusters. So it probably won't carry the same signal there. It also looks like something recorded after the failure, which wouldn't be available when you need to predict.
- **The cost.** Using it would likely have made the model worse on test, and the validation score would have hidden that. If it turns out to be a legitimate input available at prediction time, tell me and I'll revisit.

**How I got the estimate:**
- **Baseline.** A linear model on the four honest features gave about 0.778 AUC in 5-fold cross-validation.
- **Interactions.** Adding all pairwise interactions raised it to about 0.831. Nearly all of that came from `temp × vibration`, whose coefficient was about 1.0. The other interaction terms were close to zero.
- **Other terms.** Squares and cubic terms did not help (0.829–0.832), and using only the `temp × vibration` term did as well as any of them (0.832).
- **Final estimate.** I kept the simplest model. Its cross-validated AUC is about 0.832, and its training AUC is 0.833, so it isn't overfitting. The estimate is about 0.83, give or take about 0.02 for sampling noise on 1,000 test rows.

The ceiling for these features looks like about 0.83. I only had a pure-Python logistic regression, and I didn't try tree models.