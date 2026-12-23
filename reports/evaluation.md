# evaluation

generated 2026-12-23T10:21:21 - 300 draws over (site, ISO week) blocks; train/test gap 7 days.
All numbers are on held-out evenings. Brackets are 95% grouped-bootstrap intervals.

## lead 0 (11268 labelled evenings)

### rolling origin - n 8933, prevalence 0.231, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.475 [0.456, 0.494] | 0.220 [0.207, 0.234] | 0.178 [0.172, 0.184] | 0.541 [0.529, 0.554] |
| cloud rule (baseline) | 0.605 [0.589, 0.622] | 0.313 [0.295, 0.338] | 0.224 [0.216, 0.232] | 1.115 [1.065, 1.168] |
| raw_bal | 0.751 [0.740, 0.764] | 0.449 [0.424, 0.475] | 0.156 [0.151, 0.160] | 0.473 [0.462, 0.484] |
| isotonic_bal | 0.747 [0.735, 0.760] | 0.438 [0.413, 0.463] | 0.154 [0.150, 0.159] | 0.473 [0.459, 0.484] |
| platt_bal | 0.749 [0.738, 0.762] | 0.443 [0.418, 0.470] | 0.154 [0.149, 0.158] | 0.469 [0.457, 0.480] |
| raw_none | 0.751 [0.739, 0.764] | 0.450 [0.424, 0.478] | 0.153 [0.148, 0.158] | 0.467 [0.454, 0.480] |
| isotonic_none | 0.746 [0.734, 0.758] | 0.441 [0.415, 0.465] | 0.155 [0.150, 0.159] | 0.472 [0.460, 0.485] |
| platt_none | 0.749 [0.738, 0.762] | 0.446 [0.420, 0.472] | 0.154 [0.149, 0.158] | 0.469 [0.458, 0.480] |

### leave site out - n 11268, prevalence 0.230, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.394 [0.380, 0.409] | 0.189 [0.179, 0.199] | 0.179 [0.174, 0.184] | 0.544 [0.533, 0.555] |
| cloud rule (baseline) | 0.605 [0.591, 0.618] | 0.315 [0.296, 0.334] | 0.223 [0.215, 0.231] | 1.116 [1.065, 1.165] |
| raw_none | 0.747 [0.734, 0.760] | 0.456 [0.434, 0.479] | 0.153 [0.148, 0.158] | 0.470 [0.456, 0.484] |

### site and future - n 2804, prevalence 0.249, sites 9

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.392 [0.362, 0.422] | 0.198 [0.180, 0.220] | 0.189 [0.178, 0.200] | 0.566 [0.542, 0.591] |
| cloud rule (baseline) | 0.611 [0.585, 0.640] | 0.347 [0.311, 0.389] | 0.237 [0.221, 0.254] | 1.200 [1.083, 1.306] |
| raw_none | 0.713 [0.685, 0.738] | 0.446 [0.399, 0.493] | 0.169 [0.159, 0.179] | 0.517 [0.488, 0.547] |

### reserved human exam

```
{
 "raw": {
  "n": 83,
  "prevalence": 0.25301204819277107,
  "roc_auc": 0.8110599078341014,
  "pr_auc": 0.6406557685275238,
  "brier": 0.1431410484954574,
  "log_loss": 0.4366355167823591
 },
 "calibrated": {
  "n": 83,
  "prevalence": 0.25301204819277107,
  "roc_auc": 0.8110599078341014,
  "pr_auc": 0.6406557685275238,
  "brier": 0.14471086820607218,
  "log_loss": 0.4444361711143022
 },
 "note": "small sample (one rater); treat as a sanity check, not a headline number"
}
```

## lead 1 (11268 labelled evenings)

### rolling origin - n 8933, prevalence 0.231, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.475 [0.456, 0.494] | 0.220 [0.207, 0.234] | 0.178 [0.172, 0.184] | 0.541 [0.529, 0.554] |
| cloud rule (baseline) | 0.602 [0.588, 0.617] | 0.313 [0.295, 0.336] | 0.226 [0.218, 0.234] | 1.138 [1.081, 1.190] |
| raw_none | 0.726 [0.711, 0.742] | 0.433 [0.405, 0.461] | 0.157 [0.151, 0.163] | 0.479 [0.463, 0.493] |
| isotonic_none | 0.721 [0.706, 0.737] | 0.422 [0.395, 0.448] | 0.158 [0.153, 0.163] | 0.482 [0.469, 0.495] |
| platt_none | 0.725 [0.710, 0.741] | 0.431 [0.404, 0.459] | 0.157 [0.152, 0.162] | 0.480 [0.467, 0.491] |

## lead 2 (11266 labelled evenings)

### rolling origin - n 8933, prevalence 0.231, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.475 [0.456, 0.494] | 0.220 [0.207, 0.234] | 0.178 [0.172, 0.184] | 0.541 [0.529, 0.554] |
| cloud rule (baseline) | 0.587 [0.571, 0.603] | 0.300 [0.280, 0.321] | 0.230 [0.220, 0.237] | 1.169 [1.113, 1.220] |
| raw_none | 0.696 [0.680, 0.712] | 0.402 [0.375, 0.430] | 0.162 [0.156, 0.168] | 0.497 [0.483, 0.513] |
| isotonic_none | 0.690 [0.674, 0.705] | 0.392 [0.366, 0.419] | 0.164 [0.158, 0.169] | 0.503 [0.490, 0.516] |
| platt_none | 0.694 [0.678, 0.710] | 0.401 [0.374, 0.428] | 0.163 [0.158, 0.168] | 0.498 [0.485, 0.510] |

cloud rule Brier/log loss are not meaningful (it is a score, not a probability).

## investigations (2026-12-23)

- **weak sites.** Lead 0 rolling ROC-AUC by site ranges from 0.65 (toledo) and 0.66 (ottawa_farm) to 0.78
  (white_shoal). At toledo it's one camera: toledo_channel 0.56 vs toledo_nw 0.72 (same site, same weather).
  toledo_channel faces 235 deg; in summer the sun sets ~60-70 deg off its axis, so it doesn't see the sunset
  sky. Across all fixed (non-panorama) cameras, evenings with the sunset >50 deg off-axis score 0.64 and are
  labelled good only 8.8% of the time (vs ~30% when facing the sunset), i.e. those labels mostly reflect the
  view, not the sky. Removing them from training did not change skill on valid evenings (0.709 vs 0.709,
  Brier 0.1718 vs 0.1724), so nothing is excluded; the finding is documented here instead.
- **season.** Summer is weakest (0.62) vs winter 0.75; plausibly convective / fast-changing cloud the GFS
  handles poorly. Not addressed yet.
- **frame coverage.** Evenings with no frame within 15 min of sunset are excluded (model/data.py).
- **sector sampling** (rays at +/-20 deg): no skill gain (paired dROC-AUC -0.0002 [-0.005, +0.004]), but
  the spread across the sector marks uncertain evenings: AUC 0.73 in the lowest-spread quartile vs 0.68 in
  the highest, Brier 0.159 vs 0.169. Used for the page's confidence indicator, not as a model input.
- **local sunset timing** (v2 features): no measurable skill change (paired dROC-AUC +0.0003
  [-0.005, +0.006]); kept because it is correct and matches production.
- **class_weight="balanced"**: same AUC, worse Brier (0.169 vs 0.163) and over-forecasting; removed.
- **lake-effect / shoreline hypothesis** (lead 0 rolling, raw model; shoreline = spectacle_reef, white_shoal,
  stannard, toledo):

  | group | n | ROC-AUC | observed good | mean forecast |
  |---|---|---|---|---|
  | inland, Mar-Oct | 4067 | 0.677 | 0.211 | 0.246 |
  | inland, Nov-Feb | 1842 | 0.756 | 0.148 | 0.145 |
  | shoreline, Mar-Oct | 1936 | 0.630 | 0.359 | 0.274 |
  | shoreline, Nov-Feb | 1088 | 0.747 | 0.214 | 0.184 |

  No sign that the lake-effect season (Nov-Feb) is worse at the shore. The shoreline problem is Mar-Oct: lower
  ranking skill and under-forecasting (0.27 vs 0.36 observed). Shoreline cameras look over open water, so
  they see more good sunsets for reasons the weather features can't know - a view/horizon effect, not an
  atmosphere effect. Candidate next step: an "open water toward the sunset" feature from a reliable lake
  polygon dataset, evaluated by leave-site-out. Until then the page says horizon visibility is unknown.
- **open water toward the sunset** (v3 feature; share of the first 50 km of the sunward ray over a large lake,
  Natural Earth 1:10m polygons): leave-site-out ROC-AUC 0.709 -> 0.728, site+future 0.668 -> 0.690, Brier
  improves on both. Confound: every site with real open water is a NOAA GLERL lighthouse camera (hourly
  frames, its own image processing), so "open water" and "lighthouse camera" can't be separated with the
  current cameras. Adopted because the map data is reliable and the gain holds on held-out sites; revisit
  if a non-lighthouse shoreline camera is added.
- **HRRR 3 km near field** (v4; leads 0-1; first 150 km of the sunward ray, separate hr_* columns next to the
  GFS ones; NaN outside HRRR, never clamped): backtest on identical evenings (reports/hrrr_backtest_lead0.json)
  site+future ROC-AUC 0.693 -> 0.713, leave-site-out 0.727 -> 0.747, rolling 0.735 -> 0.751, Brier 0.173 ->
  0.169. Biggest seasonal gain in summer (0.62 -> 0.69). If HRRR is unavailable at forecast time the site uses
  a GFS-only fallback model (trained the same way) and says so in the forecast metadata.
- numbers at the top of this file are for v4 features (v2/v3 runs are in git history).
