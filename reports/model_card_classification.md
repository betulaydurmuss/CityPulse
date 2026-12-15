# Model card: air quality class tomorrow

Trained 2026-12-15 with `python -m ml.classification`.

## Task

Say whether tomorrow's daily mean PM2.5 in each of the 81 provinces will be good (below 15 µg/m³, the WHO 2021 24-hour guideline), moderate (15–25) or poor (25 and above).

- **The models beat persistence**: macro F1 0.645 against 0.637.
- Best model on macro F1: band of the regression forecast.
- Poor days caught (recall of the poor class): tomorrow in today's band 44%, decision tree 63%, random forest 36%, band of the regression forecast 38%.

## Reading the result

- **Recall against precision.** The balanced decision tree catches 63% of poor days (persistence 44%), but only 32% of its poor warnings are right. For a health warning, missing a poor day costs more than a false alarm; for a daily label, precision matters more. Macro F1 weighs the two equally.
- **The regression forecast already classifies well.** Cutting the one-day PM2.5 forecast into the same bands gives macro F1 0.675, above the dedicated random forest classifier (0.645). The number carries how far a day is from an edge; a classifier trained on labels loses that.
- **Accuracy misleads here.** Always saying "good" is right on 88% of test days and finds no moderate or poor day at all.

## Data and split

The rows of the one-day PM2.5 forecast (see its model card): 100,437 training and 14,823 test rows, test target dates from 2026-06-01 on. The test period has no full winter, so poor days are rarer there than in training:

| class | training share | test share |
| --- | --- | --- |
| good | 0.756 | 0.885 |
| moderate | 0.194 | 0.098 |
| poor | 0.050 | 0.017 |

## Models

- Baselines: the most common class every day, and persistence (tomorrow falls in today's band).
- Decision tree, class weights balanced, max_depth and min_samples_leaf from {'max_depth': [3, 4, 5, 6, 8, 10], 'min_samples_leaf': [20, 50, 100]} by grid search over a 5-fold TimeSeriesSplit on macro F1. Chosen: `{'max_depth': 6, 'min_samples_leaf': 100}`.
- Random forest, 200 trees, min_samples_leaf 4, max_features sqrt, class weights balanced per bootstrap sample, each tree on at most 10,000 rows.
- random_state = 42.

Macro F1 averages the F1 of the three classes, so the rare poor class counts as much as the common good class. Balanced accuracy is the mean recall per class.

## Results on the test period

| method | accuracy | balanced_accuracy | macro_f1 |
| --- | --- | --- | --- |
| majority | 0.885 | 0.333 | 0.313 |
| persistence | 0.901 | 0.637 | 0.637 |
| decision_tree | 0.868 | 0.721 | 0.621 |
| random_forest | 0.900 | 0.640 | 0.645 |
| forecast_band | 0.917 | 0.648 | 0.675 |

### Tomorrow in today's band

| class | precision | recall | f1 | support |
| --- | --- | --- | --- | --- |
| good | 0.952 | 0.953 | 0.953 | 13114 |
| moderate | 0.516 | 0.513 | 0.514 | 1457 |
| poor | 0.444 | 0.444 | 0.444 | 252 |

Confusion matrix (rows actual, columns predicted):

| actual | good | moderate | poor |
| --- | --- | --- | --- |
| good | 12496 | 581 | 37 |
| moderate | 607 | 747 | 103 |
| poor | 19 | 121 | 112 |

### Decision tree

| class | precision | recall | f1 | support |
| --- | --- | --- | --- | --- |
| good | 0.976 | 0.898 | 0.935 | 13114 |
| moderate | 0.411 | 0.638 | 0.500 | 1457 |
| poor | 0.324 | 0.627 | 0.428 | 252 |

Confusion matrix (rows actual, columns predicted):

| actual | good | moderate | poor |
| --- | --- | --- | --- |
| good | 11779 | 1247 | 88 |
| moderate | 286 | 930 | 241 |
| poor | 9 | 85 | 158 |

### Random forest

| class | precision | recall | f1 | support |
| --- | --- | --- | --- | --- |
| good | 0.961 | 0.941 | 0.951 | 13114 |
| moderate | 0.500 | 0.623 | 0.554 | 1457 |
| poor | 0.539 | 0.357 | 0.430 | 252 |

Confusion matrix (rows actual, columns predicted):

| actual | good | moderate | poor |
| --- | --- | --- | --- |
| good | 12340 | 763 | 11 |
| moderate | 484 | 907 | 66 |
| poor | 17 | 145 | 90 |

## The tree's first three levels

```
|--- pm2_5 <= 12.9
|   |--- pm2_5 <= 10.2
|   |   |--- pm2_5_mean7 <= 11.9
|   |   |   |--- truncated branch of depth 4
|   |   |--- pm2_5_mean7 >  11.9
|   |   |   |--- truncated branch of depth 4
|   |--- pm2_5 >  10.2
|   |   |--- pm2_5_mean7 <= 15.9
|   |   |   |--- truncated branch of depth 4
|   |   |--- pm2_5_mean7 >  15.9
|   |   |   |--- truncated branch of depth 4
|--- pm2_5 >  12.9
|   |--- pm2_5 <= 22.3
|   |   |--- pm2_5 <= 17.3
|   |   |   |--- truncated branch of depth 4
|   |   |--- pm2_5 >  17.3
|   |   |   |--- truncated branch of depth 4
|   |--- pm2_5 >  22.3
|   |   |--- pm2_5 <= 26.4
|   |   |   |--- truncated branch of depth 4
|   |   |--- pm2_5 >  26.4
|   |   |   |--- truncated branch of depth 4
```

Class indices: 0 good, 1 moderate, 2 poor. Columns ending in `_target_day` are the weather of the day being classified.

## What the forest relies on

Permutation importance on the test period (drop in macro F1 when the column is shuffled): pm2_5 0.136, pm2_5_mean3 0.044, blh_mean_target_day 0.015, pm2_5_mean7 0.013, precipitation_sum_target_day 0.010, wind_v_target_day 0.009, pressure_mean_target_day 0.008, wind_speed_mean_target_day 0.008

## Limitations

- The label is the CAMS model, not station measurements.
- Class edges are fixed health thresholds; a day just below 15 µg/m³ and one just above are different classes, so many errors are near an edge.
- Training uses the observed weather of the target day, like the forecast; with forecast weather live scores will be lower.
