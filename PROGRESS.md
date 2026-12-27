# notes

## status
- pipeline works end to end: archive frames -> sky scores -> labels -> gfs features -> model -> forecast page
- archive fully downloaded (skaping, glerl, phenocam), ~15.8k usable evenings, ~17 GB of frames
- forecast page: https://ahnafh26.github.io/Golden-Hour/ - search a town or use your location, shows chance + why
  (high cloud, clear path to the sun, low overcast, smoke), sun arc, where to look, best spots nearby
- predict.py also scores a 0.25 deg grid (41.5-50.5N, 91-74W, ~2.5k points, ~30 s) -> docs/data.json via site.py
- main page is docs/index.html (dark minimal, single file, ascii drawings in the margins, sunlight cursor trail)
- older glass/ios version kept at docs/glass.html (+ app.js, style.css)
- town search uses open-meteo geocoding, location never leaves the browser
- place page also has: side view of low/mid/high cloud along the sun ray (docs/rays.json, from predict.py),
  "evenings like this" (36 weather types from past evenings + 4 photos each, docs/analogs.json + docs/analogs/),
  and a "how this forecast works" section with the data sources
- analogs are built by hand: `python -m golden_hour.analogs` - re-run after the haiku labels are collected
- live collector every 3 min around sunset, daily job at 10:47

## results (honest evaluation, v4 features, 2026-12-23 - reports/evaluation.md)
- held-out, grouped, 7-day gap; 95% intervals from (site, week) block bootstrap; lead 0 unless noted
- ROC-AUC: future dates 0.751 [0.739, 0.764]; unseen sites 0.747; unseen site + future 0.713 [0.685, 0.738]
- by lead (rolling): 0.751 / 0.726 / 0.696 (lead 2 has no hrrr); cloud rule ~0.60
- calibrated Brier 0.154 = ~14% skill over always forecasting the typical rate
- reserved human exam (83 evenings, one rater): AUC 0.81 - sanity check only
- v4 = local sunset timing + open water toward the sunset + HRRR 3 km near field (leads 0-1)
- site forecast: 25 km grid everywhere + 5 km grid over southern ontario when hrrr is used
- weakest: summer 0.69, toledo (toledo_channel faces SW)

## findings
- heavy wildfire smoke near the sun ray halves the chance of a good sunset (13% vs 26% with none, n=235)
- smoke features add ~0.01-0.02 AUC on held-out summers (2023 0.634->0.646, 2025 0.641->0.661), nothing in winter
- cloud trend over the 3h before sunset: no gain yet on auto labels
- toledo cams were different cameras before jul 2022 (ship bow / instrument arm) - excluded

## labels
- hand ratings: 165 evenings (30 single-frame + 150-card sheet with 15 repeats) -> human:sheet via label/human.py
  - tiers good/okay/bad; ~1 in 5 good; my own repeat consistency 12/15 (80%) = realistic ceiling
  - practice split (80) for tuning the rubric, exam split (85) graded once
- auto colour labels vs my ratings (exam): catch 62%, hit 50%, AUC 0.77 - the bar haiku has to beat
- haiku labeller (claude-haiku-5-5, medium effort, 6 rated examples uploaded once + cached, 800px frames)
  - round 1 (strict wording, low effort): never said good - catch 0%
  - round 2 (generous about sun on water / low glow, medium effort, score = verdict + colour strength/extent):
    practice catch 100% hit 52% AUC 0.91
  - EXAM (85 untouched evenings): catch 76%, hit 73%, agreement 87%, AUC 0.94 vs auto 62% / 50% / 75% / 0.77
  - ~$0.0004 per evening; all 13.6k submitted as batches, the daily job's `label.claude collect` ingests them

## todo
- hand label ~300 nights (`python -m golden_hour.label.ui`) - biggest lever
- claude labels once ANTHROPIC_API_KEY is set (`python -m golden_hour.label.claude submit --n 500`)
- verify against live cams for a few weeks (`python -m golden_hour.verify`)
- ideas: lake effect cloud, second weather model to compare against

## gotchas
- skaping times are Europe/Paris, phenocam is EST (no DST)
- gfs before 2021-03-22 has no low/mid/high cloud, so training starts 2021-03-23
- eccodes decoding isn't thread safe (lock in gfs.py)
- laptop sleeping kills long jobs - keepawake.py helps but lid closed still sleeps

dec 24
- laptop slept through the 6:20 refresh and the 10:47 daily run; on wake at 2:04 pm windows started both at once.
  added a pipeline lock (golden_hour/joblock.py): the daily job waits for a running refresh, a refresh skips
  while the daily job runs. the OS drops the lock if a job crashes, so it can't get stuck.
- model files are now written to a temp file and renamed, so a forecast never loads a half-written model.

dec 26
- started a head-to-head with sunsethue (free api key in .env as SUNSETHUE_API_KEY). the daily job asks it for
  the next 3 sunsets at all 16 cameras right after our forecast (240 of 1000 free credits), pairs the two
  forecasts made within 2 h of each other, and scores both on the same webcam evenings once labelled.
  report: reports/sunsethue_benchmark.md (empty until evenings get labels).
- terms: personal non-commercial use, credit sunsethue wherever its data appears. only the api, no scraping.
- the api's /usage endpoint 500s with the key in the header (works as ?key=); /forecast is fine with the header.
- can't be validated: their score is a quality index, not a probability, so only ranking (auc) is compared,
  not calibration. labels are ours, not their definition of a good sunset. our cameras are mostly over water
  in the great lakes, and it'll be winter-only for months. their own accuracy page (59% "mostly right") is
  self-reported user ratings and isn't comparable to auc.

dec 27
- last-hour satellite update (golden_hour/nowcast.py, weather/goes.py): goes cloud-top height at sunset -60 min.
  paired test vs the same-day model: future dates 0.753 -> 0.773, unseen sites 0.751 -> 0.766, both 0.712 -> 0.752.
  each place is updated once, after its own cutoff. new task GoldenHourNowcast, every 20 min 14:50-22:10.
  verify.py scores the live update against the forecast it replaced (reports/live_check.json -> nowcast).
- canada's hrdps: public archive only starts 2026-07-09 and only has total cloud. no gain as a correction, but
  auc 0.84 when it agrees with gfs vs 0.73 when it doesn't -> used for the confidence label, tonight only.
  its live grib files run south to north, the dynamical.org archive north to south (decode() flips and checks).
- cloud gap geometry (fan, gap width, change through sunset): no gain, slightly worse on unseen sites. not used.
- page: day tabs and odds first, "above average" wording instead of "great chance", confidence behind a tap,
  one-sentence cloud diagram, direction to nearby spots, share links (gps/address links point at the forecast
  area, not the exact spot), link preview image. fixed links outside the area hanging on "loading".
