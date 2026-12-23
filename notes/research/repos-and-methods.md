# Golden Hour: related repos, literature and methodology (research notes)

Compiled 2026-12-23. "Verified" = page/README was fetched during this research. "Unverified" = from search snippets or prior knowledge, not opened.

---

## A. Open-source sunset / sky-colour projects

Overall finding: **no open-source project found that trains on a large set of rated sunset images and reports out-of-sample skill.** Almost all repos are hand-weighted heuristic scores on Open-Meteo data. Golden Hour (~12k labelled webcam evenings, LOCO evaluation) is already ahead of everything public on data and evaluation. What these repos are useful for is **feature ideas**, not benchmarks.

| Project | Approach | Features | Labels / accuracy | Reusable |
|---|---|---|---|---|
| [r-ayin/sunset-prediction](https://github.com/r-ayin/sunset-prediction) (MIT, ~35 stars, verified) | Heuristic "5-factor" weighted sum plus hard caps (rain prob >65% caps at 0.28, double-blocked overcast 0.25, cloudless 0.42) | Cloud low/mid/high at the observer plus 60 km and 150 km toward the sun azimuth; **AOD from Open-Meteo Air Quality (CAMS)**; precip probability | No trained model; README says it is a "deterministic heuristic… not… guaranteed accuracy". Ships `benchmarks/eval.py` for your own photo logs | AOD source; the cap logic is a good baseline to compare against |
| [LightChance](https://lightchance.com/about) (commercial, methods page public, verified) | Multiplicative chain: `canvas × light reach × lit share × air quality` | 10 points along the great circle; **layer-aware corridor**: at distance d the grazing ray sits at height ≈ d²/2R (0.2 km at 50 km, 1.8 km at 150 km, 7.1 km at 300 km, 9.6 km at 350 km), so only the layer the ray actually passes through counts as blocking; **cloud-base height from 12 pressure-level cloud fractions with real geopotential heights**; opacity by layer (full cover blocks 100% low / 80% mid / 50% high); ECMWF as a second model to flag disagreement | No published skill numbers | **Most reusable design idea** (see E). Easy to compute from GFS pressure-level cloud fraction (`TCDC` on isobaric levels) plus `HGT` |
| [adityampillai08/sunset-forecast](https://github.com/adityampillai08/sunset-forecast) (verified, WIP) | Planned LightGBM + SHAP on PhenoCam images + HRRR/GFS rays | 5 bearings (0, ±15°, ±30°) × 14 distances (50–700 km) × 3 layers = 210 features; CLIP embeddings + sky masks for labels | No model yet. Design rules worth copying: group by sunset event, hold out whole sites, report ROC-AUC/PR-AUC/Brier/calibration with **block-bootstrap CIs**. Documents a **sunset-time / camera timezone bug** (frames taken 41–71 min late) | Off-axis bearings (±15/30°); the timing-audit checklist; PhenoCam as an open, licence-clear image source |
| [zaurusman/sunset-predictor](https://github.com/zaurusman/sunset-predictor) (verified) | Physics score (cloud 40 / atmosphere 30 / moisture 20 / horizon 10) blended 0.4/0.6 with an HGB regressor | Point weather at the sunset hour, AOD, visibility | ML trained on **r/sunset upvotes** as the label (weak, popularity-biased). No metrics | Not much |
| [RaimundoDiaz/sunset-color-today](https://github.com/RaimundoDiaz/sunset-color-today) (verified) | Spectral transmission model (Rayleigh, Mie with AOD + Ångström, ozone Chappuis, water vapour) → CIE → sRGB, plus cloud heuristics | Clouds at 50/150/300 km along azimuth; humidity-driven aerosol growth | No validation | A physics-derived "expected redness" feature (path transmission given AOD) could feed the ML model |
| [kvnshu/horizon](https://github.com/kvnshu/horizon) + [write-up](https://medium.com/shiftcreatorspace/predicting-sunsets-with-the-weather-9612481a9d77) (verified README; blog snippet) | Flickr geotagged sunset photos scored by colour heuristics (share of orange/red/pink pixels) → model on VisualCrossing weather | Point weather | Selection bias: people only upload good sunsets. No credible metrics seen | Pixel-colour heuristics as a cheap sanity check on LLM labels |
| [briang7/sunset-quality-forecasting-system](https://github.com/briang7/sunset-quality-forecasting-system) (verified) | Model on ERA5 + Open-Meteo air quality for 50 US cities | Point weather + aerosols | **Proxy label generated from a heuristic score**, so the model learns the heuristic back (circular). Thresholds tuned per group to about 0.7 precision | Grouped per-site threshold calibration code |
| [leomancini/sunset-quality-predictor](https://github.com/leomancini/sunset-quality-predictor) (verified file list) | TF.js model trained on **webcam composite images taken before sunset** (nowcasting from images) | Images | No metrics | Idea: a short-range nowcast from the live webcam 30–60 min before sunset |
| [pavelber/sunsets](https://github.com/pavelber/sunsets) + [blog](https://medium.com/@javaap/forecasting-the-beauty-of-sunsets-1dcac0907139) (unverified detail) | Rule-based: clouds overhead plus clouds to the west after sunset | — | — | — |
| SunsetWx ([site](https://sunsetwx.com/), [NJ.com 2015](https://www.nj.com/weather/2015/12/these_3_pa_guys_may_have_figured_out_how_to_predict_awesome_sunsets.html), verified) | Proprietary. Built by Penn State meteorology students/alumni (Hallett, DeFlitch, Reppert) on the **4 km NAM** | Cloud height (high cloud good, low/mid bad), moisture | Tuned on anecdotal reports. Independent check: **AUC 0.67** (Pierson, below) | Confirms the "high cloud + clear corridor" prior |
| Sunsethue, Alpenglow, SunsetBot | Proprietary | "Ray-based" (Sunsethue) | No public validation (unverified) | — |

Other GitHub searches ("webcam sunset dataset", "cloud sunset machine learning", "sunset rating CNN", "phenocam sunset") returned nothing relevant.

---

## B. Academic and technical work

**Pierson, "Detecting and predicting beautiful sunsets using social media data"** (Stanford, ~2016) — [PDF](https://cs.stanford.edu/~emmap1/sunset_paper.pdf), verified. The closest prior work.
- Label: 1.2M geotagged Instagram #sunset posts in 10 US cities (incl. Chicago), Oct 2015–May 2016. Daily counts normalised by city mean, then residualised on weekday and a quadratic in sunset time. "Beautiful" = top 15% per city.
- Label validity: 3 coders on paired images agreed 86% of the time and preferred high-count days 75–80% of the time.
- Results (random 50/50 split, logistic regression, **observed weather at sunset rather than forecasts**): humidity alone AUC 0.64, cloud cover 0.64, weather only 0.69, all features incl. previous day 0.71. On a 580-point subset, SunsetWx scored AUC 0.67 against 0.72 for univariate humidity.
- Persistence: P(beautiful | yesterday beautiful) = 34% vs 12% otherwise, and the effect mostly fades by a week of lag. **Implication: neighbouring days are correlated, so time splits need buffers.**
- Data released (supplementary zip linked in the paper; not downloaded). Could serve as a weak external check for Chicago.
- Context: Golden Hour's ~0.72 LOCO AUC on *forecast* features is in the same range as the best published number, which used *observed* features and a random split. That makes ours a harder and more honest setting.

**Physics**
- Corfidi, *The Colors of Sunset and Twilight*, NOAA SPC 2014 — [page](https://www.spc.noaa.gov/publications/corfidi/sunset/), verified. Clean air gives the most vivid colours; pollution and haze usually dull them. High and mid clouds (cirrus, altocumulus) are the "screen". Volcanic stratospheric aerosol produces strong afterglows.
- Zerefos et al. 2007, ACP, red-to-green ratios in 1500–1900 sunset paintings track volcanic aerosol optical depth — [HAL](https://hal.science/hal-00296303v1) (follow-up 2014 ACP, unverified). Supports AOD and stratospheric aerosol as features. Smoke (HMS) is the tropospheric analogue; GEFS-Aerosols or CAMS AOD would be the continuous version.
- Pierson found sunsets were *better* on higher-NO₂/CO days in cities. This conflicts with Corfidi's "clean air" view and is likely confounded (calm, dry, anticyclonic days). Expect a non-monotonic aerosol effect: moderate helps, heavy greys out. LightChance encodes the same assumption.

**Webcam and sky labelling**
- AMOS (Archive of Many Outdoor Scenes) — [MVRL](https://mvrl.cse.wustl.edu/datasets/amos/). Hundreds of millions of webcam frames.
- SkyFinder — [site](https://cs.valdosta.edu/~rpmihail/skyfinder/), [Zenodo](https://zenodo.org/records/5884485). About 90k AMOS frames from 53 webcams with sky masks. Useful for a sky-segmentation model so that labels and colour features use sky pixels only.
- Laffont et al. 2014, *Transient Attributes* (SIGGRAPH/TOG) — [ACM](https://dl.acm.org/doi/10.1145/2601097.2601101), [supplement](http://transattr.cs.brown.edu/files/TransientAttributes-supplementary.pdf). 101 webcams, 40 crowd-rated attributes. My recollection is that these include "sunset", "glowing", "beautiful", "colorful" and "clouds" (unverified). A possible pretraining or validation source for an image-side rater.
- Sunkavalli et al. 2008 CVPR, colour change modelling in time-lapse — [PDF](https://vigir.missouri.edu/~gdesouza/Research/Conference_CDs/IEEE_CVPR_2008/data/papers/071.pdf). Background only.

---

## C. Methodology to adopt

References: Roberts et al. 2017, *Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure*, Ecography — [doi](https://doi.org/10.1111/ecog.02881). Niculescu-Mizil & Caruana 2005, *Predicting good probabilities with supervised learning* (ICML; RF and boosted trees are systematically miscalibrated; unverified link). van den Goorbergh et al. 2022, JAMIA, *The harm of class imbalance corrections for risk prediction models* (verified via Scholar listing): imbalance corrections cause strong miscalibration and give no AUC gain. Verification practice: WWRP/WGNE Joint Working Group on Forecast Verification Research pages at https://www.cawcr.gov.au/projects/verification/ (standard reference, not fetched), and Wilks, *Statistical Methods in the Atmospheric Sciences*.

### C1. Blocking: the key correlation is *across cameras on the same evening*
All 13 cameras on one evening share one synoptic pattern, so their labels are correlated. LOCO alone still trains on the *same dates* from other cameras, which leaks weather-regime information and measures "new place, known days". The deployment question is "new day, possibly new place". Use three splits:
1. **Rolling-origin (forward-chaining) by date**, with a **≥7-day embargo** between train and test (Pierson's persistence fades within about a week). Folds by season or year.
2. **LOCO** (place generalisation), with folds grouped by camera.
3. **Combined site + future**: train on cameras ≠ c and dates < T; test on camera c and dates ≥ T + gap. This is the honest headline number.

Within any random-ish CV, use `groups = date` (or ISO week) so one evening never straddles folds.

```python
import numpy as np
from sklearn.model_selection import StratifiedGroupKFold, GroupKFold

# group by evening so all cameras on one date stay together
date_groups = df["date"].values
sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=0)
for tr, te in sgkf.split(X, y, groups=date_groups): ...

# combined camera + future holdout with embargo
def site_time_splits(df, cutoffs, gap_days=7):
    for T in cutoffs:
        for cam in df.camera.unique():
            tr = np.where((df.camera != cam) & (df.date < T))[0]
            te = np.where((df.camera == cam) &
                          (df.date >= T + np.timedelta64(gap_days, "D")))[0]
            if len(te): yield tr, te
```

### C2. Grouped bootstrap confidence intervals
Resample **dates** (clusters), not rows, then recompute AUC, Brier and so on from the out-of-fold predictions. Report a 95% percentile CI. With 13 cameras, LOCO per-camera AUCs should be shown individually; a camera bootstrap gives a wide but honest interval.

```python
def cluster_bootstrap(y, p, groups, metric, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    uniq = np.unique(groups); idx = {g: np.where(groups == g)[0] for g in uniq}
    stats = []
    for _ in range(n):
        s = np.concatenate([idx[g] for g in rng.choice(uniq, len(uniq))])
        if len(np.unique(y[s])) == 2: stats.append(metric(y[s], p[s]))
    return np.percentile(stats, [2.5, 50, 97.5])
```

### C3. Calibration
- **Drop `class_weight="balanced"`** for the probability model. It inflates predicted probabilities for the minority class and buys essentially nothing in AUC (van den Goorbergh 2022). If it is kept for ranking, recalibrate afterwards. Never show raw balanced-RF probabilities as "% chance".
- Calibrate **out of fold** with the same grouped splitter. Isotonic regression needs plenty of data (sklearn warns against it at ≪1000 calibration samples). With ~12k rows, isotonic is fine globally; use sigmoid (Platt) for per-camera or small subsets. In sklearn ≥1.8 there is also `method="temperature"`.
- Calibrate the **ensemble output**, not each member separately. Averaging RF + HGB changes the shape of the probabilities.
- For time drift, fit the calibrator on the most recent block (prefit + `FrozenEstimator`, sklearn ≥1.6).

```python
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.frozen import FrozenEstimator

splits = list(StratifiedGroupKFold(5, shuffle=True, random_state=0)
              .split(X, y, groups=date_groups))
cal = CalibratedClassifierCV(base_model, method="isotonic", cv=splits)  # iterable of (train,test)
cal.fit(X, y)

# or: model fit on older data, calibrated on a later held-out block
cal_recent = CalibratedClassifierCV(FrozenEstimator(fitted_model), method="sigmoid")
cal_recent.fit(X_recent, y_recent)
```

### C4. What to report (forecast-verification style)
For every split, on out-of-fold predictions:
- **Brier score** and **Brier skill score** against a climatology reference. The reference should be per-camera × month base rate, computed on training data only, not one global prevalence. Include the **Murphy decomposition** (reliability, resolution, uncertainty).
- **Log loss** and its skill against climatology.
- **ROC-AUC** with cluster-bootstrap CIs, and **PR-AUC (average precision)** shown next to the prevalence, which is its no-skill baseline.
- **Reliability diagram**: 10 quantile bins with per-bin counts, a sharpness histogram, and bootstrap error bars. Use `calibration_curve(y, p, n_bins=10, strategy="quantile")`. Treat ECE as secondary because it depends on the binning.
- **Baselines** to beat: climatology; persistence (yesterday's label at the same camera, which Pierson shows carries real skill); a SunsetWx-style heuristic (high cloud present and low/mid cloud along the corridor below a threshold); a single-feature humidity logistic regression.
- **Stratify by lead time** (GFS forecast hour). Training on analyses or short leads and then serving 48 h forecasts overstates skill.
- **Thresholds** (for "go out tonight" alerts): choose on the validation folds only, by maximising expected utility or fixing precision, then freeze the threshold and report it on the final time holdout. Do not tune on the test fold. Hit rate, false-alarm ratio, CSI and Peirce/Heidke skill scores are the meteorological standard for the resulting yes/no forecast.

---

## D. Label quality

- **Agreement statistics.** Cohen's κ for Haiku vs one human. Use **quadratic-weighted κ** if the labels are ordinal (e.g. 1–5). Fleiss' κ for more than two raters on the same items. **Krippendorff's α** (ordinal) handles any number of raters and missing ratings, so it is the best single choice. Python: `sklearn.metrics.cohen_kappa_score(weights="quadratic")`, `statsmodels.stats.inter_rater.fleiss_kappa`, and the `krippendorff` package.
- **Human ceiling.** Have a second person blind-rate 80–100 of the 165 evenings. Human–human α is the ceiling; Haiku–human α near that ceiling means the LLM labels are as good as another human. Pierson's paired-choice coders agreed 86%, which shows aesthetic sunset judgments are fairly consistent.
- **Tuning leakage.** Haiku was *tuned* on the 165 human ratings, so agreement measured on the same 165 is optimistic. Keep a frozen human holdout (e.g. 50 new evenings) that is never used for prompt tuning. Report agreement and confusion there, split by camera and season.
- **Evidence on LLM annotators.** LLM labels can match or beat crowd workers (Gilardi et al. 2023, PNAS, [doi](https://doi.org/10.1073/pnas.2305016120)), but performance varies a lot by task and must be validated against human labels task by task (Pangakis et al., [arXiv 2306.00176](https://arxiv.org/abs/2306.00176)). Combining LLM and human labels can beat either alone ([arXiv 2402.16795](https://arxiv.org/abs/2402.16795)). These are text tasks; image aesthetic labelling is unverified territory, which is all the more reason to measure it.
- **Evaluate against humans too.** Report the model's AUC and Brier against the *human* labels on the holdout as well as against Haiku labels. The gap shows how much label noise caps measured skill.
- **Noise handling:**
  - Use Haiku's ordinal score or probability as a soft target instead of a hard 0/1 threshold.
  - Run confident-learning checks (cleanlab, Northcutt et al. 2021 JAIR; unverified link) on out-of-fold predictions to surface likely mislabels, especially night, glare, fog-on-lens and camera-offline frames. Send the top items for human review.
  - Add a cheap pixel-colour score (orange/red/pink share in the sky mask, as kvnshu does) as a sanity check: big LLM-vs-pixel disagreements should be reviewed.
  - Prediction-powered inference (Angelopoulos et al. 2023, Science; arXiv 2301.09443, unverified link) uses a small human-labelled set to debias metrics estimated on LLM labels.

---

## E. Ranked recommendations (value ÷ effort)

1. **Fix the evaluation protocol** (high value, low effort): date-grouped folds, rolling origin with a 7-day embargo, the combined camera + future holdout as the headline, cluster-bootstrap CIs by date. Expect the headline AUC to drop somewhat below 0.72; that number is the true one.
2. **Remove `class_weight="balanced"` and calibrate the ensemble out of fold** (high value, low effort). Isotonic with ≥1000 calibration rows, sigmoid otherwise. Publish a reliability diagram and Brier/BSS against per-camera-month climatology on the site.
3. **Add baselines** (high value, low effort): climatology, persistence, a SunsetWx-style heuristic, humidity-only logistic regression. Report skill relative to them, which is the meteorological norm.
4. **Human-label audit** (high value, low–medium effort): frozen 50–100 evening human holdout, a second rater, Krippendorff α (Haiku vs human, human vs human), and model metrics against human labels.
5. **Layer-aware corridor features** (high value, medium effort): blocking at distance d counted only in the layer containing the ray height (≈ d²/2R plus observer height), cloud-base height from GFS isobaric `TCDC` + `HGT`, and opacity weights by layer. Also add ±15° bearings and humidity (Pierson's top single predictor). A physically motivated interaction like this is exactly what trees learn slowly from ~12k rows.
6. **Lead-time-aware training and evaluation** (medium–high value, medium effort): build training features from the same GFS lead times that the site serves (archived forecasts, not f000), and report skill by lead.
7. **Continuous aerosol** (medium value, medium effort): AOD from CAMS (via the Open-Meteo air-quality API, as r-ayin does) or GEFS-Aerosols alongside HMS smoke polygons, letting the model learn a non-monotonic effect.
8. **Second NWP model / disagreement feature** (medium value, medium effort): ECMWF open-data IFS 0.25°. Use model spread as an uncertainty signal and show it, like LightChance does.
9. **Label noise tooling** (medium value, low–medium effort): soft targets, cleanlab review queue, sky-mask pixel-colour cross-check (SkyFinder masks or a simple segmentation model).
10. **Image nowcast** (lower priority, high effort): use the live webcam 30–60 min before sunset (leomancini idea) to update the forecast on the day.

Not recommended: Flickr, Instagram or Reddit-upvote labels (selection and popularity bias); heuristic proxy labels (circular).
