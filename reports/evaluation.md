# evaluation

generated 2026-12-23T05:39:07 - 300 draws over (site, ISO week) blocks; train/test gap 7 days.
All numbers are on held-out evenings. Brackets are 95% grouped-bootstrap intervals.

## lead 0 (11268 labelled evenings)

### rolling origin - n 8933, prevalence 0.231, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.475 [0.456, 0.494] | 0.220 [0.207, 0.234] | 0.178 [0.172, 0.184] | 0.541 [0.529, 0.554] |
| cloud rule (baseline) | 0.605 [0.589, 0.622] | 0.313 [0.295, 0.338] | 0.224 [0.216, 0.232] | 1.115 [1.065, 1.168] |
| raw_bal | 0.733 [0.721, 0.747] | 0.426 [0.400, 0.455] | 0.160 [0.156, 0.165] | 0.485 [0.473, 0.496] |
| isotonic_bal | 0.727 [0.714, 0.741] | 0.416 [0.392, 0.444] | 0.158 [0.153, 0.163] | 0.485 [0.471, 0.498] |
| platt_bal | 0.731 [0.719, 0.745] | 0.422 [0.397, 0.451] | 0.157 [0.152, 0.162] | 0.479 [0.467, 0.490] |
| raw_none | 0.735 [0.722, 0.749] | 0.429 [0.402, 0.457] | 0.157 [0.151, 0.162] | 0.477 [0.464, 0.491] |
| isotonic_none | 0.729 [0.715, 0.743] | 0.417 [0.392, 0.444] | 0.158 [0.153, 0.163] | 0.484 [0.471, 0.497] |
| platt_none | 0.733 [0.720, 0.747] | 0.425 [0.399, 0.454] | 0.157 [0.152, 0.162] | 0.478 [0.466, 0.490] |

### leave site out - n 11268, prevalence 0.230, sites 10

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.394 [0.380, 0.409] | 0.189 [0.179, 0.199] | 0.179 [0.174, 0.184] | 0.544 [0.533, 0.555] |
| cloud rule (baseline) | 0.605 [0.591, 0.618] | 0.315 [0.296, 0.334] | 0.223 [0.215, 0.231] | 1.116 [1.065, 1.165] |
| raw_none | 0.727 [0.713, 0.740] | 0.438 [0.415, 0.462] | 0.157 [0.152, 0.162] | 0.482 [0.468, 0.496] |

### site and future - n 2804, prevalence 0.249, sites 9

| predictor | ROC-AUC | PR-AUC | Brier | log loss |
|---|---|---|---|---|
| prevalence (baseline) | 0.392 [0.362, 0.422] | 0.198 [0.180, 0.220] | 0.189 [0.178, 0.200] | 0.566 [0.542, 0.591] |
| cloud rule (baseline) | 0.611 [0.585, 0.640] | 0.347 [0.311, 0.389] | 0.237 [0.221, 0.254] | 1.200 [1.083, 1.306] |
| raw_none | 0.693 [0.665, 0.717] | 0.421 [0.377, 0.467] | 0.173 [0.162, 0.183] | 0.529 [0.502, 0.560] |

### reserved human exam

```
{
 "raw": {
  "n": 83,
  "prevalence": 0.25301204819277107,
  "roc_auc": 0.8264208909370199,
  "pr_auc": 0.6597243094580196,
  "brier": 0.14051764532973168,
  "log_loss": 0.4278506083058801
 },
 "calibrated": {
  "n": 83,
  "prevalence": 0.25301204819277107,
  "roc_auc": 0.8264208909370199,
  "pr_auc": 0.6597243094580196,
  "brier": 0.14312637960276747,
  "log_loss": 0.43933345438822485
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
| raw_none | 0.713 [0.699, 0.728] | 0.414 [0.387, 0.443] | 0.160 [0.154, 0.165] | 0.487 [0.470, 0.500] |
| isotonic_none | 0.705 [0.690, 0.720] | 0.399 [0.374, 0.427] | 0.161 [0.155, 0.166] | 0.489 [0.476, 0.502] |
| platt_none | 0.711 [0.697, 0.726] | 0.411 [0.384, 0.439] | 0.160 [0.154, 0.165] | 0.487 [0.473, 0.499] |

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
- numbers above (top of this file) are for v3 features; the v2 run is reports history in git.
