<p align="center"><img src="web/public/icon.svg" width="88" alt=""></p>

<h1 align="center">Golden Hour</h1>

<p align="center"><strong>I trained a machine learning model to predict sunsets.</strong><br><br>It learned from 11,000+ real evenings, checks 700 km of sky toward the sun,<br>and takes one last look from a satellite an hour before sunset.<br>Type any address in Ontario and it tells you if tonight's worth it.</p>

<p align="center">
  <a href="https://golden-hour-self.vercel.app/"><strong>Try it live</strong></a>
  · <a href="#how-it-works">How it works</a>
  · <a href="#does-it-actually-work">Does it actually work?</a>
  · <a href="#run-it-yourself">Run it</a>
</p>

<p align="center"><a href="https://golden-hour-self.vercel.app/"><img src="notes/screenshots/v4-home.png" width="860" alt="Golden Hour home page: Will the sky light up tonight? with a search box over a sunset scene with the CN Tower, Parliament Hill, a lighthouse, pines and a canoe"></a></p>

<table align="center">
  <tr>
    <td align="center"><strong>11,000+</strong><br>evenings it learned from</td>
    <td align="center"><strong>700 km</strong><br>of sky checked per forecast</td>
    <td align="center"><strong>0.75 vs 0.61</strong><br>my model vs a simple cloud rule</td>
    <td align="center"><strong>0.76</strong><br>in a city it had never seen</td>
  </tr>
</table>

## What I built

- **My own dataset.** I matched years of public webcam photos with the weather forecast from each of those days.
- **A grader with my taste.** I rated 165 evenings myself, then tuned an AI to grade the rest the same way. On 85 of
  mine that I'd held back, it agreed with me 87% of the time.
- **A model that follows the light.** It doesn't just check the clouds above you. It traces the path from you to the
  setting sun and looks for anything in the way.
- **A last check from space.** An hour before sunset, live satellite data updates the odds. In testing it caught 51%
  of the good sunsets instead of 45%, with the same number of false alarms.
- **Tests that are hard to cheat.** It trains on the past and gets tested on the future. My first version looked better
  than it was, so I found the leak and rebuilt the test.
- **A forecast that runs itself.** New odds come out of the cloud three times a day, with my laptop off.

## What you get

Type a town, an address or a landmark. You get:

- **One number.** The chance of a sunset worth photographing. A typical evening is about 25%.
- **A plan.** The best light window, the sunset time and which way to face.
- **The reason.** An animated picture shows if the light can reach the clouds above you, or if something blocks it.
- **Somewhere to go.** A map of the whole province, coloured by tonight's odds.

<p align="center"><img src="notes/screenshots/v4-phone.png" width="780" alt="Three phone screens: a 66% forecast for Algonquin, the path of the light diagram, and the accuracy chart"></p>

<p align="center"><img src="notes/screenshots/v4-map.png" width="860" alt="Map of southern Ontario coloured by the chance of a good sunset, with the odds at each sunset spot"></p>

## How it works

A great sunset needs two things: clouds overhead to catch the colour, and a clear path for the light to reach
them. That light skims in from hundreds of kilometres away, so the weather right above you is only half the story.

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

1. **Collect real sunsets.** Sixteen public webcams at 13 places in Ontario, Quebec, Michigan and Ohio, going back to 2021.
2. **Grade them.** I rated 165 evenings by hand first. I used about half to tune how Claude Haiku grades, and kept the
   other half to test it. Then it graded the rest. If the camera missed the sunset, the evening is left out, not counted as a bad one.
3. **Match the weather.** For each evening I sample low, mid and high cloud from the NOAA forecast issued beforehand,
   along the line toward that place's own sunset, out to 700 km. Wildfire smoke and open water count too.
4. **Learn the pattern.** A random forest and gradient-boosted trees are averaged, then calibrated so the
   percentages mean something.
5. **Check from space.** About an hour before sunset, the GOES satellite shows where the clouds really are and the
   odds are recalculated. It only uses images that were already out at that moment, in testing and live.

The forecast covers about 5 km around you in southern Ontario, and about 25 km further north or on later evenings.

## Does it actually work?

I tested it on evenings the model never saw in training. Pick one good evening and one dull one at random: how
often does the good one get better odds? (That's ROC-AUC. It isn't the same as being right 75% of the time.)

| Forecast for | Score | 95% range | Better than always guessing the average by |
|---|---|---|---|
| Same day | **0.75** | 0.74–0.76 | 13.6% |
| 1 day ahead | **0.73** | 0.71–0.74 | 11.5% |
| 2 days ahead | **0.70** | 0.68–0.71 | 8.5% |
| Simple cloud rule | 0.61 | | |
| Coin flip | 0.50 | | |

The last column is Brier skill. The same-day test covers 8,933 camera-evenings across 10 of the places.

- **The odds hold up.** When it said about 52%, the evening was good 52% of the time. From about 25% up it's within
  a point or so. Below that it runs up to 4 points high.
- **The satellite helps.** On cameras it had never seen, on later dates, the last look raised the score from
  **0.71 to 0.75**. At the same false-alarm rate it caught 51% of the good evenings, up from 45%.
- **It works in a city.** One webcam watches the sunset behind downtown Montreal. I left Montreal out of training
  completely, then predicted 974 evenings there. It scored **0.76** (0.73–0.79), against 0.62 for the cloud rule.
  [City test](reports/city_test.json)
- **The test is strict.** It trains on the past, skips a 7-day gap, then tests on the future. My first version scored
  0.72 on an easier test where nearby cameras leaked between training and testing, so I fixed the test. The same
  model scored lower after that. Today's 0.75 comes from better weather data.

### What to keep in mind

- **What counts as "good" is my taste.** I set the standard with my own ratings, and AI used it to grade the other
  11,000+ evenings. Against my held-back ratings alone, the forecast scored 0.81 on 83 evenings. That's a small sample.
- **Live results are too early to call.** So far there are 59 same-day camera-evenings. The forecast scores 0.77 and the
  simple cloud rule 0.79. That's far too few to say which is better, so it keeps collecting. [Live check](reports/live_check.json)
- **It can't see your view.** Trees, buildings and hills aren't included. The Montreal camera is on a tower above the
  rooftops, so street level is untested, and it's only one city. Its better evenings there also turned out good more
  often than forecast.
- **Summer is the hardest season:** 0.69, against 0.75–0.78 the rest of the year.
- **The far north is coarser.** The 3 km weather model ends around 52.6°N, so places like Fort Severn use the 25 km one.

Everything is in the [full evaluation](reports/evaluation.md).

<details>
<summary><strong>What I tried and what it was worth</strong></summary>

<br>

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

</details>

## What it's built with

| Part | Tools |
|---|---|
| Forecast | Python, scikit-learn, NOAA GFS and HRRR, GOES satellite data |
| Site | React, Vite, a custom WebGL sky, MapLibre |
| Running it | A Google Cloud worker makes the forecasts, Cloud Storage holds them, Vercel serves the site |

The worker refreshes the forecast at 06:20, 12:40 and 15:10 Toronto time, and checks for satellite updates every 20
minutes in the afternoon and evening. So the site stays fresh with my laptop off. If a forecast is more than 30 hours
old, the page says so.

## Run it yourself

**Just the site.** The repo includes a saved forecast, so this works right away:

```bash
cd web
npm ci
npm run dev    # http://localhost:5199
npm test
```

Address search uses Photon by default. To use Esri, put your own `VITE_ESRI_KEY` in `web/.env.local`. The key ends up
in the browser, so lock it to your own site and to geocoding only.

<details>
<summary><strong>The whole pipeline</strong></summary>

<br>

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

The cloud worker only makes forecasts. Collecting webcam photos and retraining happen on this schedule.
`scripts/install_forecast_worker.sh` sets the worker up.

</details>

<details>
<summary><strong>Project layout</strong></summary>

<br>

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
| `web/` | The site: React, a WebGL sky and the maps, with its own tests |
| `docs/` | Forecast files and photos the site reads, plus the previous version of the page |
| `reports/` | Evaluation report, metrics and the version manifest |
| `notes/` | Plan, findings, research notes and before/after screenshots |
| `tests/` | Pytest suite for the forecast code |

</details>

## Data and credits

| What | Source |
|---|---|
| Webcam archives | [Skaping](https://www.skaping.com/), [NOAA GLERL](https://www.glerl.noaa.gov/) lighthouse cameras, [PhenoCam](https://phenocam.nau.edu/) (AAFC Ottawa) |
| Cloud forecasts | [NOAA GFS 0.25°](https://registry.opendata.aws/noaa-gfs-bdp-pds/) and [NOAA HRRR](https://registry.opendata.aws/noaa-hrrr-pds/) via the AWS Open Data archive |
| Cloud tops from satellite | [NOAA GOES-16/19](https://registry.opendata.aws/noaa-goes/) cloud-top height via the AWS Open Data archive |
| Canadian cloud forecast | HRDPS, Environment and Climate Change Canada ([licence](https://eccc-msc.github.io/open-data/en/licence/)); backtest archive processed by [dynamical.org](https://dynamical.org/catalog/eccc-hrdps-forecast/) |
| Wildfire smoke | [NOAA Hazard Mapping System](https://www.ospo.noaa.gov/products/land/hms.html) |
| Lakes | [Natural Earth](https://www.naturalearthdata.com/) 1:10m |
| Address search | Powered by [Esri](https://www.esri.com/), with [Photon](https://photon.komoot.io/) (OpenStreetMap data) as backup; towns from [Open-Meteo](https://open-meteo.com/) geocoding |
| Maps | [MapLibre](https://maplibre.org/) with [OpenFreeMap](https://openfreemap.org/) tiles, © OpenStreetMap contributors; hills from [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) |
| Some UI pieces | [React Bits](https://reactbits.dev/) by David Haz ([licence](web/src/bits/LICENSE.md)) |
| Labels | My own ratings, then Claude Haiku (Anthropic) |

## What's next

- More evenings rated by me, across all four seasons
- A second person rating them, to see how much people disagree on what a good sunset is
- A test in Toronto
- Enough live results to compare with the test above

Notes along the way: [PROGRESS.md](PROGRESS.md) and [notes/plan.md](notes/plan.md).

---

Built by [Ahnaf Hanif](https://ahnafhanif.ca/) · [LinkedIn](https://www.linkedin.com/in/ahnafhanif1/) · [GitHub](https://github.com/ahnafh26)
