# Build progress

Build plan (agreed 2026-12-22). Each step is committed separately.

- [x] 1. Repo skeleton, sun geometry, camera registry
- [x] 2. Archive adapters + backfill downloader (start full download)
- [x] 3. Live evening collector + Windows scheduled task
- [x] 4. Frame quality gate + sky crop toward the sun
- [x] 5. GFS weather download + sun-ray features
- [x] 6. Labelling: hand-label UI + Claude auto-labeller
- [x] 7. Rule-based v0 score + model training/evaluation
- [x] 8. Daily Ontario prediction

## Log
- 2026-12-22: Verified archives by sampling sunset frames (see cameras.yaml `status`). Thunder Bay Island rejected
  (views face N/E/S).
- 2026-12-22: Step 2 done. `python -m golden_hour.backfill` downloads -20..+30 min (Skaping, 10-min) or the 3 frames
  nearest sunset (GLERL/PhenoCam), indexed in `golden_hour.sqlite`. Resumable; stops below 15 GB free disk.
  Backfill limited to >= 2015 (no GFS pairing before). Full run started in background (log: `backfill.log`).
- 2026-12-22: Step 3 done. `golden_hour.collect` saves live frames -30..+40 min around sunset for `live: true`
  cameras; Windows task `GoldenHourCollect` runs it every 3 min (install: `scripts/install_task.ps1`).
  Note: the PC must be awake around sunset for live collection.
- 2026-12-22: Step 4 done. `golden_hour.sky`: per-camera sky regions (cameras.yaml `sky`), quality gate (greyscale
  night mode, dark, blown out, fog), colour metrics (warm-hue fraction, colourfulness), and automatic 360-pano
  azimuth calibration from the brightest sky column at sunset -> `calibration.json`.
  TODO: run `python -m golden_hour.sky calibrate` once Skaping backfill has ~100+ nights per camera, then
  `python -m golden_hour.sky score --rescore` and eyeball `sky preview <cam>` sheets.
- 2026-12-22: Step 5 done. `golden_hour.weather.gfs` pulls GFS 0.25 LCDC/MCDC/HCDC/TCDC/RH2/PWAT via byte ranges
  from AWS (2021-03-23+, GFS v16), cropped to the Great Lakes box (~50 KB/day). Leads: 0 = 12Z same day (~10 h),
  1 = ~34 h, 2 = ~58 h. `golden_hour.weather.features` samples 13 points along the sunset azimuth to 700 km and
  builds features + a hand-written `rule_score` -> `features_lead{0,1,2}.csv`.
- 2026-12-22: Step 6 done. `golden_hour.label`:
  - `auto` - weak labels from sky colour metrics, ranked per camera (`auto:color-v1`), usable without any API.
  - `claude` - Claude Opus 5.5 vision + structured outputs (Gate/Scene/Scales schema in `label/schema.py`) through
    the Message Batches API. **Needs Anthropic credentials (ANTHROPIC_API_KEY) - not set on this machine yet.**
    Test with `python -m golden_hour.label.claude one <cam> <date>`, then `submit --n 300` / `collect`.
  - `ui` - local hand-labelling page at http://localhost:8765 (`python -m golden_hour.label.ui`). Label ~300 nights
    to measure how well Claude's grades agree with yours.
- 2026-12-22: Step 7 done. `golden_hour.model.train`: label priority human > claude > auto; time-based split
  (test = most recent 20% of dates); compares coin flip, `rule_score`, random forest (200 trees) and gradient
  boosting; saves models to `~/golden-hour-data/models/lead{N}.joblib`, metrics to `reports/metrics.json`.
  First run (partial backfill, auto labels only, lead 0): AUC coin 0.51, rule 0.54, RF 0.70, GB 0.69.
- 2026-12-22: Step 8 done. `python -m golden_hour.predict` scores 24 Ontario sunset spots for tonight + 2 evenings from
  the newest GFS cycle -> `~/golden-hour-data/forecast/latest.html`. `scripts/daily.py` (task `GoldenHourDaily`,
  10:47 daily) refreshes archive frames, forecasts, scores, labels, features, retrains and predicts.
- 2026-12-22 (05:00): Panorama calibration done (`calibration.json`, 6 Skaping panos, residual spread 28-49 deg,
  inside the +/-45 deg crop). Re-scored all 40k frames, auto labels now 10,968 nights. Validation tuning showed
  hyperparameters barely matter (all ~0.64 AUC) - label noise is the limit. Final saved model is now an RF+GB
  average (`golden_hour/model/ensemble.py`). Test AUC (3,638 rows from 2025-11-30): lead0 RF 0.64 / GB 0.67 /
  ens 0.65; lead1 0.65 / 0.67 / 0.67; lead2 0.63 / 0.64 / 0.64; coin 0.52, rule 0.50-0.52.
- 2026-12-22 (06:10): GLERL + PhenoCam backfill finished (GLERL 9,757 nights, PhenoCam 1,625; frames 17 GB).
  The Skaping thread had died at 04:51 on "database is locked" while the rescore held a long write transaction -
  fixed (scorer commits every 200 rows; backfill survives DB errors) and restarted for the remaining ~2,200 nights.
  Retrained on 13,742 auto-labelled nights: test AUC (3,874 rows from 2025-11-07) lead0 RF 0.67 / GB 0.69 /
  ens 0.68; lead1 0.68 / 0.69 / 0.69; lead2 0.66 / 0.67 / 0.67; coin 0.51-0.52, rule 0.52-0.54.
- 2026-12-22 (13:15): Laptop was in Modern Standby 06:16-13:13, freezing the Skaping backfill and delaying the
  10:47 daily run (it started on wake). Added `golden_hour/keepawake.py` (SetThreadExecutionState) around the
  backfill and the daily pipeline so Windows won't idle-sleep mid-job (a closed lid still sleeps). Restarted the
  Skaping backfill (~1,950 nights left).

## Next steps
- Keep the laptop plugged in with the lid open around sunset (live collector) and while backfills run.
- Let the backfill finish (resumable: `python -m golden_hour.backfill`), then re-run score/label/features/train.
- Hand-label ~300 nights in the UI; add Anthropic credentials and run Claude labels; compare agreement.
- Better labels -> retrain; publish forecast page; Ontario twists (lake-effect, smoke/CAMS, model agreement).
