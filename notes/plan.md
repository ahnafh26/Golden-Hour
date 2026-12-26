# trustworthy forecast plan

Working plan for making Golden Hour a trustworthy, location-specific forecast. Stages run in order:
correctness and measurement first, then the weather pipeline, then the UI. Tick items off as they land.

## baseline findings (2026-12-23, before any of this work)

Timing
- every location uses one network-wide valid time: `gfs.target_valid_time` = sunset at (45.5N, 79W) + 30 min,
  rounded to the hour. Cameras' real sunset is -53..+70 min off it (p5 -43, p95 +45); 28% of camera-evenings
  are more than 30 min off. On the site grid the offset is -66..+79 min depending on season and longitude.
- training uses 12Z runs only (fh ~10 h for lead 0). Production takes the newest cycle and maps forecast hour
  to a model with `round((fh - 10) / 24)`. Lead hours, run and valid time aren't recorded per forecast.

Space
- the site grid is 0.25 deg (~25 km), the native GFS spacing; the page bilinearly interpolates the
  probability between grid points, which implies more precision than the weather has.
- `features._interp` clamps samples outside the GFS crop silently (0.2% of grid ray samples in June).
- one narrow ray per location; no sector, no spatial spread.
- no terrain or horizon model. The page doesn't say horizon visibility is unknown.

Evaluation (`model/train.py`)
- one time split (last 20%) + leave-one-camera-out with GB. Cameras at the same site (rigaud base/summit,
  toledo nw/channel, blue mountain x2) are separate groups, so site-level leakage is possible.
- metrics: ROC-AUC and a balanced accuracy whose threshold is picked from the test prevalence (leaks test info).
- no PR-AUC, Brier, log loss, reliability, confidence intervals, prevalence baseline, or calibration.
- RF uses class_weight="balanced", which distorts predict_proba; the page shows raw predict_proba as a
  "% chance".
- human:sheet labels (incl. the 85-evening exam set) are mixed into training.

Ground truth
- labels: 12,022 claude-haiku + 162 human:sheet; rubric/labeller version is implicit (model name only).
- frame coverage isn't checked: an evening with frames only at -30/0/+30 min (hourly / 30-min cams) is
  rated the same as one with full 10-min coverage.

Refresh / publish
- one daily run at 10:47; forecast built from whatever cycle is newest. data.json and rays.json are written
  separately (no shared version id). No staleness flag on the page. Missing smoke shows "n/a" on the page
  but goes into the model as NaN (handled by GB, RF imputes?) - check.

## plan

Stage 1 - correctness + measurement (do first)
- [x] evaluation module: rolling-origin by month, leave-site-out (site field), site+future combined;
      ROC-AUC, PR-AUC, Brier, log loss, reliability bins, precision/recall at validation-chosen thresholds;
      grouped bootstrap CIs (blocks = site x week); prevalence + cloud-rule baselines; by lead/season/site
- [x] reserve the human exam set: never in training, calibration, thresholds; report on it separately
- [x] calibration: out-of-fold isotonic/Platt on the final ensemble; compare class_weight balanced vs none
- [x] per-location sunset time: interpolate forecast hours around each location's own sunset, same code
      for training and production; download the missing historical hours (T-1, T+1)
- [x] production uses only runs published by issue time; record issue time, run, valid time, lead hours,
      source model, feature version, model version, fallbacks in every forecast
- [x] out-of-domain samples flagged (not clamped silently); missing smoke = unknown
- [x] tests: sunset timing, DST, lead-hour selection, site/date isolation, coverage edges, missing data,
      calibration isolation, forecast/profile version consistency

Stage 2 - weather pipeline
- [x] evaluate HRDPS (Ontario) / HRRR (where covered): see notes/research/apps-and-data.md
      HRDPS: total cloud only (no layers), ~30-day archive -> not usable for training as-is.
      HRRR: native L/M/H cloud + smoke, AWS archive from 2014, covers Ontario to ~52N -> best candidate.
      NEEDS A DECISION: backfill is ~20+ GB of downloads (lead 0 only) before any backtest.
- [x] HRRR adopted (user ok'd the download): backtest site+future 0.693 -> 0.713; retrained + calibrated;
      GFS kept for the distant ray; gfs-only fallback model; 5 km site grid over southern ontario
- [x] sector sampling (several rays + spatial spread): no skill gain, but spread marks uncertain evenings -> confidence
- [x] lake-effect / shoreline hypothesis: no winter penalty at the shore; open-water views under-forecast
      Mar-Oct (view effect) - see reports/evaluation.md.
- [x] open water toward the sunset (Natural Earth lakes) as a feature: site+future 0.668 -> 0.690;
      confounded with lighthouse cameras (documented)

Stage 3 - ground truth + live verification
- [x] version label sources, rubric, camera config, frame coverage; coverage check per evening
      (coverage done: label/coverage.py; 'missed' evenings excluded - see model/data.py)
- [~] more human ratings across seasons/regions; second rater subset for disagreement
      tooling ready: `calibrate --second-rater` (50 evenings) + `label.agreement` (kappa). needs a person.
- [x] archive predictions before sunset; evaluate against later observations by fixed lead buckets,
      excluding evenings used in training (verify.py; forecasts already archived per issue time)
- [~] head-to-head with Sunsethue on the same camera-evenings (sunsethue.py, started 2026-12-26).
      fetched right after our daily forecast, paired within 2 h, scored by AUC with a bootstrap over
      evenings -> reports/sunsethue_benchmark.md. needs ~4 weeks of evenings before it means anything.

Stage 4 - refresh + publish
- [x] separate inference (several times a day, esp. after new runs) from retraining/backfill
- [x] validate outputs; publish data + profiles atomically with one version id; stale/incomplete flags

Stage 5 - interface
- [x] above the fold: location (+ refine pin), explicit date, outlook, calibrated probability, separate
      confidence, sunset time + direction, viewing window (estimate), last update + weather resolution
- [x] town-centre vs exact pin; coverage boundary messages; "horizon visibility unknown"
- [x] readable type for explanations, mono for numbers; fewer animations on critical numbers
- [x] analogues described as weather analogues from other places, with how photos were picked
- [x] nearby spots: distance setting, straight-line labels, map links, no trips for trivial differences
- [x] accessibility: keyboard suggestions/spots, focus, ARIA, reduced motion, loading/empty/denied/offline/stale
- [x] before/after screenshots (desktop + mobile)

## findings so far (2026-12-23)
- quick evaluation, lead 0 (reports/evaluation.md): ROC-AUC rolling 0.695 [0.685, 0.708], leave-site-out
  0.707 [0.696, 0.719], site+future 0.674 [0.653, 0.696]. Earlier "0.72" grouped by camera and let
  same-site cameras leak; 0.674 is the honest headline for "new place, future date".
- cloud rule baseline ~0.60; Brier skill vs prevalence only ~8% - real but modest.
- class_weight="balanced": no AUC gain, inflated probabilities (top decile 0.60 vs 0.42 observed).
  Production now unweighted + Platt calibration fitted out of fold. Calibrated probabilities top out ~0.45.
- human exam (84 evenings, one rater): AUC 0.78 raw / 0.79 calibrated - small, sanity check only.
- per-location sunset timing: implemented in training + production; historical T-1/T+1 hours downloading,
  then v1 vs v2 comparison.

## what can't be validated
- HRDPS layered cloud: ECCC publishes only total cloud for HRDPS/RDPS (research note); no multi-year free archive.
- precision below the ~25 km GFS cell: no ground truth at street level; the page shows the cell, not the pin.
- horizon obstruction (trees/buildings): no reliable data - page must say "horizon visibility unknown".
- one human rater: inter-rater agreement unknown until a second person rates the subset.

## later findings
- frame coverage: 7.8k full / 7.2k sparse / 2.8k missed camera-evenings; GLERL hourly cams (white shoal,
  spectacle reef, stannard, toledo) have no 'full' evenings. Missed evenings labelled good 45% vs 20%.
- live site bug found: docs/analogs/*.jpg were gitignored, so the analogue photos 404'd; fixed.
- screenshots: notes/screenshots/before-* and after-* (desktop 1440x900, mobile 390x844).

## overnight summary (2026-12-23)
- stage 1 done: grouped evaluation + CIs + baselines, calibration, reserved exam, local sunset timing
  (no measurable skill change), lead/run/version metadata, OOD flags, tests (20 passing)
- stage 3: frame coverage + 'missed' exclusion; live verify by lead bucket; optional public report link
- stage 4: refresh task (06:20/12:40/15:10) separate from daily retrain; atomic versioned publish + stale notice
- stage 5: new above-the-fold layout, confidence separate from chance, resolution/horizon honesty, pin refine,
  nearby-spot noise rule, accessibility, analogue wording; before/after screenshots in notes/screenshots
- open: HRRR backfill decision, second human rater, lake-effect test, summer weakness, toledo_channel view
- versions: reports/versions.json (rubric hash, cameras.yaml hash, label sources/rubric versions, frame
  coverage, model versions); models carry rubric_version + cameras_version; new AI labels store the rubric
  hash and the example evenings used. Existing haiku labels predate this: rubric round 2 per git history.
- colourful sky vs scenic foreground / camera processing: the rubric tells the labeller to judge the sky
  only and ignore foreground and lights; not separately measured (would need a foreground-only check).
