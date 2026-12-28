<h1 align="center">Golden Hour</h1>

<p align="center">An Ontario sunset forecast that checks the clouds from space about an hour before sunset.</p>

<p align="center">
  <a href="https://golden-hour-self.vercel.app/"><strong>Try the live forecast</strong></a>
  · <a href="#how-it-works">How it works</a>
  · <a href="#how-accurate-is-it">Evaluation</a>
</p>

<p align="center"><img src="docs/hero/share.jpg" width="760" alt="Golden Hour sunset artwork"></p>

## Should I head out tonight?

Search for a spot to compare the next three evenings, see when the best light is expected, and find which way to look. Golden Hour matches more than 11,000 camera-evenings with archived NOAA forecasts and samples cloud layers along the direction of the setting sun.

**The last-hour satellite check raised ROC-AUC from 0.712 to 0.752** on held-out historical data from unseen cameras and later dates. At the same false-alarm rate, it caught **51% of sunsets graded good, up from 45%**. Most webcam grades came from Claude. Live verification is ongoing. [Satellite backtest](reports/nowcast_test.json)

<p align="center"><img src="notes/screenshots/v3-phone.png" width="300" alt="Golden Hour mobile forecast for Barrie showing the odds, best light, sunset time and viewing direction"></p>

## How it works

```mermaid
flowchart LR
  A[Webcams facing sunset<br/>years of archived frames] --> B[Label each evening<br/>good / not good]
  C[NOAA GFS 25 km + HRRR 3 km<br/>cloud forecasts issued 0-2 days before] --> D[Sample cloud along a ray<br/>toward the setting sun, 0-700 km]
  B --> E[Tree ensemble<br/>+ probability calibration]
  D --> E
  E --> F[Three-day Ontario forecast]
  G[NOAA GOES cloud tops] --> H[Last-hour update]
  F --> H
```

1. **Cameras.** Sixteen public webcams that face the sunset: ski hills, Great Lakes lighthouses and a research
   farm tower in Ontario, Quebec, Michigan and Ohio. The pipeline downloads frames around each sunset going back
   to 2021 and keeps collecting new evenings live.
2. **Labels.** Each evening is graded from its frames by Claude Haiku against a fixed rubric, with a colour-based
   score as a fallback. A separate set of hand-rated evenings is held back for testing and never trained on.
   Evenings where the camera missed the sunset window are left out instead of being counted as bad sunsets.
3. **Weather features.** For every camera-evening the low, mid and high cloud forecast is sampled along the
   compass direction of that place's own sunset, timed to its own sunset. That gives cloud overhead, the gap at
   the horizon and cloud further out. HRRR (3 km) adds a sharper first 150 km where it covers. Wildfire smoke
   (NOAA HMS) and open water toward the sunset are also features.
4. **Model.** A random forest and gradient-boosted trees are averaged, then calibrated. In the historical test,
   forecasts averaging 30% corresponded to a 31% rate of evenings graded good.
5. **Last-hour update.** About an hour before each place's sunset, cloud tops seen by the GOES satellite are added
   and the chance is recalculated. Only images already published at that moment are used, in testing and live.
6. **Forecast.** Every day the newest weather runs through the model on a grid over Ontario. The grid is
   ~5 km across southern Ontario where HRRR covers it and ~25 km elsewhere. The site is static: two JSON files
   are validated and replaced atomically, and the page warns if the forecast is more than 30 hours old.

## How accurate is it?

All numbers come from evenings the model never saw during training, scored against the labels above: mostly
Claude's grades of webcam photos, not human ratings. The brackets are 95% intervals from a
bootstrap over (site, week) blocks. Full report: [reports/evaluation.md](reports/evaluation.md).

| Forecast for | ROC-AUC (0.5 = coin flip) | Brier skill vs. always guessing the average |
|---|---|---|
| tonight | **0.75** [0.74, 0.76] | 13.6% |
| tomorrow | **0.73** [0.71, 0.74] | 11.5% |
| in 2 days | **0.70** [0.68, 0.71] | 8.5% |

- **Testing on future evenings only.** The model is trained on the past and tested on later quarters, with a
  7-day gap in between.
- **Testing on places it hasn't seen.** Whole cameras are left out of training and tested on. The score is 0.75
  for tonight. On unseen cameras *and* future dates together, the hardest test, it is 0.71 [0.69, 0.74].
- **Calibrated.** From about 25% upward, the forecast percentage matches how often those evenings were good to
  within a point. Below that it runs 3–4 points high.
- **Hand-rated check.** On 83 evenings one person rated by hand, which were never used in training, the
  ROC-AUC is 0.81. That's a small sample with one rater, so it's a sanity check, not a headline number.
- **Baselines.** A hand-written cloud rule scores 0.61 on the same evenings.

An early version reported 0.72, but that test was too easy: nearby cameras appeared in both the training and
the test data. Under the fixed test the same model scored lower. Today's 0.75 comes from better inputs (the 3 km
HRRR forecast and open water), measured with the stricter test.

### What was tried and what it was worth

Every addition gets the same paired test: same evenings, with and without it.

| Idea | Result | Used for |
|---|---|---|
| **NOAA GOES satellite**, one hour before sunset | Clear gain. ROC-AUC on future dates 0.753 → **0.773**, unseen cameras 0.751 → **0.766**, unseen cameras and dates 0.712 → **0.752** (difference 0.028 to 0.052). At the same false-alarm rate it catches 51% of good evenings instead of 45% on that last test | The last-hour update |
| **Canada's HRDPS model** (total cloud) | Correcting the chance with it: no gain (0.792 → 0.787). But same-day forecast ROC-AUC was 0.84 on evenings when it agreed with NOAA about the cloud and 0.73 when it didn't, over 1,422 camera-evenings since July 2026 | Confidence only |
| **Cloud-gap geometry** (a fan of rays, gap width, change through sunset) | No gain: 0.750 → 0.750 on future dates, 0.716 → 0.716 on unseen cameras and dates | Not used |

The satellite test compares against a forecast from the 12Z weather run, the one the model is trained on. A
satellite sees cloud tops, so it can miss low cloud under a high deck.

Reports: [satellite](reports/nowcast_test.json), [HRDPS](reports/hrdps_test.json),
[geometry](reports/geometry_test_lead0.json).

### Limits

- **Your exact view isn't modelled.** Trees, buildings and hills between you and the sunset are unknown.
- **The weather grid isn't street-level.** The forecast covers a ~5 km (south) or ~25 km (north) area, not your
  exact spot. The page says which one it is using.
- **The far north is coarser.** HRRR ends around 52.6°N, so places like Sandy Lake and Fort Severn use the
  25 km GFS data only.
- **The training cameras face open sky**, often over water. Performance in a dense city is not directly
  measured.
- **Summer is the hardest season** (ROC-AUC 0.69, against 0.75–0.78 in other seasons).

## Data and credits

| What | Source |
|---|---|
| Webcam archives | [Skaping](https://www.skaping.com/), [NOAA GLERL](https://www.glerl.noaa.gov/) lighthouse cameras, [PhenoCam](https://phenocam.nau.edu/) (AAFC Ottawa) |
| Cloud forecasts | [NOAA GFS 0.25°](https://registry.opendata.aws/noaa-gfs-bdp-pds/) and [NOAA HRRR](https://registry.opendata.aws/noaa-hrrr-pds/) via the AWS Open Data archive |
| Cloud tops from satellite | [NOAA GOES-16/19](https://registry.opendata.aws/noaa-goes/) cloud-top height via the AWS Open Data archive |
| Canadian cloud forecast | HRDPS, Environment and Climate Change Canada ([licence](https://eccc-msc.github.io/open-data/licence/readme_en/)); backtest archive processed by [dynamical.org](https://dynamical.org/catalog/eccc-hrdps-forecast/) |
| Wildfire smoke | [NOAA Hazard Mapping System](https://www.ospo.noaa.gov/products/land/hms.html) |
| Lakes | [Natural Earth](https://www.naturalearthdata.com/) 1:10m |
| Address search | Powered by [Esri](https://www.esri.com/), with [Photon](https://photon.komoot.io/) (OpenStreetMap data) as backup; towns from [Open-Meteo](https://open-meteo.com/) geocoding |
| Map | [Leaflet](https://leafletjs.com/) with © OpenStreetMap contributors |
| Labels | Claude Haiku (Anthropic) plus hand ratings |

## Run it yourself

Requires Python 3.11+. Data (frames, forecasts, models; tens of GB with the full archive) lives outside the
repo in `~/golden-hour-data`, or wherever `GOLDEN_HOUR_DATA` points.

```bash
python -m venv ~/golden-hour-data/.venv
~/golden-hour-data/.venv/Scripts/python -m pip install -r requirements.txt -r requirements-dev.txt   # Windows path
```

Claude labelling needs `ANTHROPIC_API_KEY` in a `.env` file (gitignored). Without it, the colour-based labels
are used.

```bash
python -m golden_hour.backfill               # download archived frames around each sunset
python -m golden_hour.weather.gfs            # GFS cloud forecasts for those evenings (also: weather.hrrr, weather.smoke)
python -m golden_hour.label.auto             # colour-based labels (label.claude for rubric labels)
python -m golden_hour.weather.features       # build features
python -m golden_hour.model.train            # train + calibrate
python -m golden_hour.model.evaluate         # write reports/evaluation.md
python -m golden_hour.nowcast train          # last-hour satellite model (downloads GOES scans the first time)
python -m golden_hour.weather.hrdps_archive  # once, for the HRDPS grid; needs icechunk, xarray and zarr
python -m golden_hour.predict                # forecast the next three evenings
python -m golden_hour.site                   # validate and export docs/data.json
python -m pytest -q                          # tests
```

On Windows, `scripts/install_task.ps1` schedules everything: a collector every 3 minutes, a daily
retrain-and-publish at 10:47, forecast refreshes at 06:20, 12:40 and 15:10, and the satellite update every
20 minutes from 14:50 to 22:10 (it does nothing until a sunset is an hour away). They never run at the same time.

## Project layout

| Path | What |
|---|---|
| `cameras.yaml` | Camera registry: location, facing, archive dates, source |
| `golden_hour/sources/` | One adapter per webcam archive |
| `golden_hour/backfill.py`, `collect.py` | Download archived frames; collect new evenings live |
| `golden_hour/sky.py` | Frame quality checks and the sky crop toward the sun |
| `golden_hour/label/` | Claude rubric labeller, colour labels, hand-rating sheets, rater agreement, frame coverage |
| `golden_hour/weather/` | GFS, HRRR, HRDPS, GOES, smoke and lake data; sun-ray feature extraction |
| `golden_hour/model/` | Training, calibration and the evaluation report |
| `golden_hour/predict.py`, `site.py` | Forecast grid; validated, atomic export for the site |
| `golden_hour/nowcast.py` | Last-hour satellite update |
| `golden_hour/verify.py` | Scores published forecasts against what the cameras saw |
| `web/` | The site: React, a WebGL sky, and the maps (`npm install`, then `npm run dev` inside it) |
| `docs/` | Forecast files and photos the site reads, plus the previous version of the page |
| `reports/` | Evaluation report, metrics and the version manifest |
| `notes/` | Plan, findings, research notes and before/after screenshots |
| `tests/` | Pytest suite |

## Status

Vercel serves the site. The Google Cloud forecast worker uses the trained models to refresh the three-day
forecast at 06:20, 12:40 and 15:10 Toronto time and checks for satellite updates every 20 minutes during
the afternoon and evening. It publishes the forecast JSON to Cloud Storage. Vercel serves those files
through same-origin URLs. The worker does not collect webcam frames or retrain the models.

Remaining work: more hand-rated evenings across seasons and a second rater to measure how much people
disagree about what counts as a good sunset. See
[PROGRESS.md](PROGRESS.md) and [notes/plan.md](notes/plan.md).
