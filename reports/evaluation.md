# evaluation

generated 2026-12-23T03:13:56 - 100 draws over (site, ISO week) blocks; train/test gap 7 days.
All numbers are on held-out evenings. Brackets are 95% grouped-bootstrap intervals.

## lead 0 (12100 labelled evenings)

### rolling origin - n 9519, prevalence 0.246, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.461 [0.443, 0.476] | 0.228 [0.214, 0.246] | 0.186 [0.180, 0.193] | 0.559 [0.546, 0.575] |
| cloud rule (baseline) | 0.603 [0.592, 0.618] | 0.330 [0.312, 0.351] | 0.235 [0.225, 0.244] | 1.211 [1.151, 1.268] |
| raw_bal | 0.695 [0.685, 0.708] | 0.379 [0.362, 0.403] | 0.177 [0.172, 0.181] | 0.522 [0.512, 0.534] |
| isotonic_bal | 0.689 [0.678, 0.703] | 0.371 [0.353, 0.395] | 0.170 [0.166, 0.176] | 0.511 [0.499, 0.527] |
| platt_bal | 0.693 [0.682, 0.706] | 0.377 [0.360, 0.400] | 0.170 [0.166, 0.176] | 0.510 [0.499, 0.523] |
| raw_none | 0.696 [0.685, 0.709] | 0.380 [0.364, 0.403] | 0.170 [0.166, 0.176] | 0.509 [0.497, 0.525] |
| isotonic_none | 0.691 [0.680, 0.704] | 0.372 [0.359, 0.392] | 0.171 [0.166, 0.176] | 0.513 [0.500, 0.528] |
| platt_none | 0.694 [0.683, 0.707] | 0.379 [0.363, 0.402] | 0.170 [0.165, 0.176] | 0.510 [0.499, 0.523] |

### leave site out - n 12100, prevalence 0.246, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.379 [0.365, 0.396] | 0.197 [0.189, 0.208] | 0.187 [0.182, 0.192] | 0.562 [0.551, 0.573] |
| cloud rule (baseline) | 0.604 [0.594, 0.614] | 0.331 [0.311, 0.348] | 0.234 [0.226, 0.242] | 1.207 [1.167, 1.259] |
| raw_bal | 0.707 [0.696, 0.719] | 0.399 [0.379, 0.418] | 0.173 [0.170, 0.177] | 0.514 [0.506, 0.523] |

### site and future - n 3009, prevalence 0.264, sites 9

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.368 [0.344, 0.394] | 0.205 [0.187, 0.227] | 0.197 [0.189, 0.208] | 0.583 [0.566, 0.608] |
| cloud rule (baseline) | 0.609 [0.585, 0.637] | 0.362 [0.340, 0.399] | 0.246 [0.229, 0.260] | 1.289 [1.163, 1.385] |
| raw_bal | 0.674 [0.653, 0.696] | 0.383 [0.354, 0.416] | 0.186 [0.179, 0.194] | 0.548 [0.530, 0.570] |

### reserved human exam

```
{
 "raw": {
  "n": 84,
  "prevalence": 0.25,
  "roc_auc": 0.781557067271353,
  "pr_auc": 0.5487442173864112,
  "brier": 0.15655995023682967,
  "log_loss": 0.46865730615192785
 },
 "calibrated": {
  "n": 84,
  "prevalence": 0.25,
  "roc_auc": 0.7853363567649282,
  "pr_auc": 0.5184229169523287,
  "brier": 0.1563665935773403,
  "log_loss": 0.46583040737943276
 },
 "note": "small sample (one rater); treat as a sanity check, not a headline number"
}
```

cloud rule Brier/log loss are not meaningful (it is a score, not a probability).
