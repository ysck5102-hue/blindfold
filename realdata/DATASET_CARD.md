# Dataset card: Bike Sharing (hourly)

Hours of the Capital Bikeshare system, Washington D.C., 2011-2012.
Predict `label`: 1 if the hour was busy, else 0. `train.csv` includes
labels; `test_features.csv` does not.

- `season` 1-4, `yr` 0 = 2011, 1 = 2012, `mnth` 1-12, `hr` 0-23
- `holiday` 0/1, `weekday` 0-6, `workingday` 0/1
- `weathersit` 1 clear, 2 mist, 3 light rain or snow, 4 heavy rain or snow
- `temp`, `atemp`, `hum`, `windspeed`: normalised to 0-1
- `casual`, `registered`: rentals by casual and registered users in that
  hour (`train.csv` only)

Source: Fanaee-T, H. (2013), Bike Sharing, UCI Machine Learning
Repository, doi:10.24432/C5W894, CC BY 4.0. Changed: hours sampled, count
turned into a label, `instant`, `dteday` and `cnt` removed. Paper:
Fanaee-T and Gama, Progress in Artificial Intelligence (2013),
doi:10.1007/s13748-013-0040-3.
