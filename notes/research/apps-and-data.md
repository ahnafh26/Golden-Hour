# Sunset forecast products and weather data for Ontario

Research date: 2026-12-23. Every claim has a link. Anything marked **(unverified)** I could not confirm from a primary source. Items marked **(checked directly)** I confirmed myself by listing the live servers (dd.weather.gc.ca, hpfx.collab.science.gc.ca, noaa-hrrr-bdp-pds) on 2026-12-22/23.

---

## A. Existing sunset / sky-quality forecast products

### Summary table

| Product | Stated inputs | Output | Verification claims |
|---|---|---|---|
| SunsetWx (and its Sunburst API) | Originally NAM 4 km for the US and GFS elsewhere. Uses moisture, pressure and cloud cover at several levels, gives cirrus-type upper cloud the most weight, and penalises thick low cloud ([FiveThirtyEight](https://fivethirtyeight.com/features/how-to-avoid-boring-sunsets), [CBS](https://www.cbsnews.com/news/how-meteorologists-can-now-forecast-the-best-sunsets), [PSU](https://www.psu.edu/news/academics/story/forecasting-beauty-student-alums-make-model-predict-vivid-sunsets-sunrises)). Patent: [US 10,459,119 "predicting sunset vibrancy"](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10459119) | Quality map (Poor, Fair, Good, Great) | Tuned against photos. No published accuracy figure. One photographer's 9–10 night test found it right about 50% of the time ([Peltier 2017](https://www.jmpeltier.com/2017/05/17/review-skyfire-sunsetwx-predicting-sunrise-sunset/)) |
| Alpenglow (iOS) | Cloud cover, moisture and pressure at several altitudes. Its own pages disagree on the source: one says ICON, another says NAM and GFS, and the App Store credits SunsetWx ([forecast-model](https://alpenglowapp.com/forecast-model.md), [App Store](https://apps.apple.com/us/app/sunset-predictions-alpenglow/id978589174)). User field reports are said to refine the model | Percentage score. Pages give different thresholds for "good": 50% on one, 60% on another ([will-sunset-be-good-tonight](https://alpenglowapp.com/will-sunset-be-good-tonight.md), [sunset-today](https://alpenglowapp.com/sunset-today.md)) | None published. Its source attributions conflict **(unverified which is current)** |
| Sunsethue (web, API) | Ray-casting model. Phase 1 traces rays from each cell toward the sun to find clouds that can be lit ("reflection potential"). Phase 2 casts 3D rays from the observer toward the sunset sector. Surface humidity enters only as a small post-processing penalty, and no aerosols are used ([whitepaper](https://sunsethue.com/whitepaper)). Moved from GFS to ICON because GFS cloud forecasts, "particularly for low clouds", were not good enough ([news](https://sunsethue.com/news/new-model-icon)). Runs ICON at 0.25°, hourly steps, 4 runs a day, 72 h horizon ([technicals](https://sunsethue.com/about/technicals)) | Score from 0 to 100%, not a probability. Separate experimental **uncertainty metric** built from spatial variance, temporal variance and lead time ([whitepaper](https://sunsethue.com/whitepaper), [uncertainty](https://sunsethue.com/uncertainty)) | "Internal case study", no figures yet ([news](https://sunsethue.com/news/new-model-icon)) |
| Skyfire (The Photo Ephemeris, **not PhotoPills**) | A proprietary algorithm on cloud and humidity from several models: a global ensemble (4 days), GFS and GEM (global, 1 day), NAM, HRRR and RAP (North America, 1 day) ([TPE help](https://photoephemeris.com/en/help/photo-ephemeris-web/using-photo-ephemeris-web-part-11-skyfire)). Also said to use cloud type, height, gap light and satellite data ([Fstoppers](https://fstoppers.com/apps/would-you-know-best-time-and-place-shoot-sunrise-and-sunset-now-theres-app-78297)) | "Possibility of strong color" as a percentage on a map. Clear areas are left uncoloured, overcast shows white, and colour runs blue to red ([TPE iOS](https://photoephemeris.com/en/help/tpe-for-ios/viewing-skyfire-map-overlays)) | Claimed 87% accuracy against an 80% goal, with no method given. Peltier found it right "just over 50%" ([Peltier](https://www.jmpeltier.com/2017/05/17/review-skyfire-sunsetwx-predicting-sunrise-sunset/)). Subscriptions stopped being sold on the web in February 2025 ([TPE help](https://photoephemeris.com/en/help/photo-ephemeris-web/using-photo-ephemeris-web-part-11-skyfire)) |
| Sunblush (iOS, 2026) | Apple Weather low, mid and high cloud at the moment of sunset ([App Store](https://apps.apple.com/app/id6762225490)) | A verdict from Muted to Spectacular, a one-line reason, and a confidence label that firms up as sunset nears. Says it gives "a likelihood, never a promise" | Has a "track record" view comparing forecasts with what users saw. No figures |
| Ember (iOS) | Several weather sources (some from Apple Weather), altitude, and custom ML models trained on curated data and user photos ([App Store](https://apps.apple.com/ca/app/ember-vivid-sunset-prediction/id6502885454)) | A 9-day score, plus a view of the probabilities behind each score | Marketing claims only |
| SkyCandy, My Sunset, Solora, Sunset Check | SkyCandy lists Sunburst by SunsetWx as its data API ([App Store](https://apps.apple.com/us/app/id1263477198)). The others are not documented | Scores, map overlays (My Sunset) | None |
| "Burning Clouds" | **Could not find** an app by that name ([search results](https://apps.apple.com/us/app/-/id1263477198) turned up only the apps above) | — | — |
| meteoblue | No sunset-quality product found. Offers cloud cover on 56 levels plus low, mid and high aggregates, and an AOD 550 nm map. Warns that low cloud and fog are hard for models ([clouds](https://content.meteoblue.com/en/research-education/specifications/weather-variables/clouds/), [air quality](https://content.meteoblue.com/en/research-education/specifications/weather-variables/air-quality/)) | Raw layers, multimodel comparison pages ([example](https://www.meteoblue.com/en/weather/forecast/multimodel/sunset_canada_13495379)) | Has a general verification page ([meteoblue](https://content.meteoblue.com/en/research-education/weather-data-accuracy/)) |
| Windy | No sunset product. Low cloud is below about 800 hPa (about 2 km), mid is 800–450 hPa, high is above 450 hPa ([community](https://community.windy.com/topic/17948/how-does-ecmwf-or-gfs-separate-in-cloud-layers-their-total-cloud-cover/3), [community](https://community.windy.com/topic/4117/clouds)) | Layer maps | — |
| Ventusky | No sunset product. Models: GFS, GEM, ICON, ICON-EU, HRRR, NBM and others; HRDPS was not listed ([help](https://www.ventusky.com/webview/help.php)) | Layer maps | — |
| Clear Outside | Hourly low, mid, high and total cloud for 7 days. The source model is not disclosed **(unverified)** ([site](https://clearoutside.com/page/app/), [App Store](https://apps.apple.com/us/app/clear-outside/id921555752)) | Colour-coded hourly grid | — |

### Takeaways from section A

1. **No product publishes verifiable accuracy.** The only independent check (Peltier, about 10 evenings) put both SunsetWx and Skyfire near a coin flip ([link](https://www.jmpeltier.com/2017/05/17/review-skyfire-sunsetwx-predicting-sunrise-sunset/)). Golden Hour's held-out ROC-AUC of about 0.72, once it is published with a reliability diagram, is already more transparency than any competitor offers.
2. **Products share the same physics:** mid and high cloud that can be lit, a clear sun-side horizon, little near-field low cloud, and dry air. Sunsethue's two-phase ray model ("can the sun reach this cloud?" and then "can the observer see that lit cloud?") is the most clearly documented version, and it is close to Golden Hour's ray approach ([whitepaper](https://sunsethue.com/whitepaper)).
3. **Others found GFS low cloud weak.** Sunsethue dropped GFS for ICON for that reason ([news](https://sunsethue.com/news/new-model-icon)). This supports moving the near-field features to a better model.
4. **Almost nobody uses aerosols.** Sunsethue lists smoke only as future work. Golden Hour's HMS smoke feature already sets it apart.

### UI patterns worth copying

- **Show data freshness.** Sunsethue shows the previous and next update times (around 05:30, 10:30, 16:30 and 22:30 UTC) ([FAQ](https://sunsethue.com/faq)). A static GitHub Pages site should show "model run X, generated at Y, next update ~Z" and grey itself out when the data is older than one cycle.
- **Separate confidence from quality.** Sunsethue has its uncertainty metric ([uncertainty](https://sunsethue.com/uncertainty)) and Sunblush has a confidence label that "firms up" closer to sunset ([App Store](https://apps.apple.com/app/id6762225490)).
- **Give a one-line reason.** Sunblush shows text such as "high clouds, open horizon". Golden Hour can generate this from its top features (near-field low cloud, mid/high cover along the ray, smoke).
- **Call it a likelihood.** Sunblush frames its output as a likelihood, and Ember shows the probabilities behind its score. Once the model is calibrated, show "about 35% chance of a vivid sunset" instead of an unlabelled score.
- **Map plus favourites.** Skyfire draws a map overlay with a legend, and shows saved places as about 30 km circles ordered by day ([TPE help](https://photoephemeris.com/en/help/photo-ephemeris-web/using-photo-ephemeris-web-part-11-skyfire)).
- **Show the viewing direction and timing.** Draw the sunset azimuth arrow, and show the window from sunset to about +20 min (the afterglow peak). Sunblush and TPE both draw sun paths on a map.
- **Track record and user reports.** Sunblush has a track-record view and Alpenglow collects field reports. Golden Hour already has webcam ground truth, so it could post "last 30 evenings: forecast vs. webcam".
- **Limit the horizon honestly.** Sunsethue stops at 72 h because cloud skill drops off ([uncertainty](https://sunsethue.com/uncertainty)).

---

## B. Weather data options for Ontario at sunset

### B1. ECCC HRDPS (2.5 km): checked directly

- **Path and naming:** `https://dd.weather.gc.ca/YYYYMMDD/WXO-DD/model_hrdps/continental/2.5km/HH/FFF/YYYYMMDDTHHZ_MSC_HRDPS_{VAR}_{LEVEL}_RLatLon0.0225_PT{FFF}H.grib2`. This is a rotated lat-lon grid at 0.0225°, with **one GRIB2 file per variable and level**, so byte-range requests are not needed (checked directly). Datamart moved to dated root folders in Nov–Dec 2024, and `/today/` stays available as an alias ([dd_info notice](https://comm.collab.science.gc.ca/mailman3/hyperkitty/list/dd_info@comm.collab.science.gc.ca/2025/9/)).
- **Runs and length:** 00, 06, 12 and 18 UTC, hourly out to 048 h (checked directly, consistent with the [HRDPS Datamart readme](https://eccc-msc.github.io/open-data/msc-data/nwp_hrdps/readme_hrdps-datamart_en). Note: the eccc-msc.github.io pages returned 404 when I fetched them, so the docs site may be moving).
- **Cloud fields, the key finding:** the only cloud-fraction field is **`TCDC_Sfc`** (total cloud). There is **no LCDC, MCDC or HCDC** (checked directly against the full file list for 18Z f000 and f024). Fields that can stand in for layers:
  - `RH`, `DEPR` (dew-point depression), `SPFH`, `TMP` and `HGT` on 28 isobaric levels from 1015 to 50 hPa. Layer cloud can be derived from these.
  - `CWAT_EATM` (column cloud water).
  - `ULWRF_NTAT` (outgoing longwave at the top of the atmosphere, which drops sharply under cold high cloud), `USWRF_NTAT` and `DSWRF_NTAT`.
  - Open-Meteo's GEM low, mid and high cloud is **derived from pressure-level RH using Sundqvist et al. (1989)** and "may not match" native total cloud ([Open-Meteo GEM docs](https://open-meteo.com/en/docs/gem-api)).
- **File sizes:** TCDC is about 3.0 MB per hour and RH at one level is about 1.4 MB (checked directly). Cropping to Ontario needs a local subset with wgrib2, cfgrib or GDAL.
- **Latency:** for the 18Z run on 2026-12-22, f000 appeared at about 20:50 UTC, f024 at 21:14 and f048 at about 21:31, so **roughly 2h50m to 3h30m** after the run time (checked directly). For a sunset around 21:45–01:00 UTC in Ontario, the 12Z run is the latest that arrives safely before an afternoon build. The 18Z run arrives around 21:00 UTC, which is marginal for winter sunsets (about 21:45 UTC in Toronto) and fine in summer.
- **GeoMet:** the same HRDPS layers are served over WMS and WCS via MSC GeoMet ([HRDPS readme](https://eccc-msc.github.io/open-data/msc-data/nwp_hrdps/readme_hrdps_en)). WCS can return an Ontario subset (exact coverage IDs **unverified**).
- **Archive:**
  - Datamart keeps **about 30 days** for every dataset ([dd_info](https://comm.collab.science.gc.ca/mailman3/hyperkitty/list/dd_info@comm.collab.science.gc.ca/2025/9/)). The root listing started at 20261124 (checked directly).
  - The HPFX mirror (`hpfx.collab.science.gc.ca`) started at 20261101, about 7 weeks back (checked directly).
  - CaSPAr ([caspar-data.ca](https://caspar-data.ca), [paper](https://typeset.io/pdf/the-canadian-surface-prediction-archive-caspar-a-platform-to-1eek6dgwio.pdf)) archives "near-surface" ECCC NWP back to about 2017. Whether it holds HRDPS cloud is **unverified**.
  - **Open-Meteo Historical Forecast API has GEM HRDPS from 2023-03-03**, but with derived layers ([docs](https://open-meteo.com/en/docs/historical-forecast-api)).
  - **In practice there is no free multi-year native HRDPS archive.** Backfilling 12k evenings from HRDPS would only be possible through Open-Meteo, from 2023 onward.
- **Licence:** the ECCC Data Servers End-use Licence, whose main requirement is attributing ECCC. The catalogue record also lists the Open Government Licence – Canada ([HRDPS readme](https://eccc-msc.github.io/open-data/msc-data/nwp_hrdps/readme_hrdps_en), [catalogue](https://catalogue.ec.gc.ca/geonetwork/srv/api/records/5b401fa0-6c29-57f0-b3d5-749f301d829d)). The usage policy asks automated retrieval to use AMQP (Sarracenia) rather than polling with wget ([usage policy](https://eccc-msc.github.io/open-data/usage-policy/readme_en)).

### B2. RDPS (10 km) and GDPS (15 km): checked directly

- **RDPS:** `model_rdps/10km/{00,06,12,18}/`. **GDPS:** `model_gdps/15km/{00,12}/`. These use the newer long variable names, for example `RDPS_TotalCloudCover_Sfc_RLatLon0.09_PT024H.grib2` and `GDPS_TotalCloudCover_Sfc_LatLon0.15_…`, plus `CloudWater_EAtm`. Again **total cloud only**, with no layers (checked directly).
- **Latency:** GDPS 12Z f024 arrived around 15:44–16:51 UTC (checked directly).
- Open-Meteo gives RDPS 3.5 days at hourly steps and GDPS 10 days ([docs](https://open-meteo.com/en/docs/gem-api)).

### B3. NOAA HRRR (3 km): checked directly

- **Ontario coverage:** I computed this from the grid definition (Lambert conformal, 1799×1059, 3 km, first point 21.138N 122.72W, standard parallel 38.5N, central meridian 97.5W) ([EMC specs](https://www.emc.ncep.noaa.gov/mmb/namgrids/hrrrspecs.html)). The upper-right corner comes out at 47.842N 60.918W, which matches the published value. The northern edge reaches about **52.6N at 97W, 52.1N at 85W and 51.4N at 78W**.
  - **Toronto, Ottawa, Sudbury, North Bay, Sault Ste. Marie, Thunder Bay, Timmins and Kenora are all inside.** Moosonee is about 45 km inside the edge.
  - A 700 km sunset ray from southern Ontario stays inside the domain.
  - Summer NW rays from Kenora or Thunder Bay can leave the domain past about 52.5N.
- **Cloud fields** in `wrfsfcf` ([inventory](https://www.nco.ncep.noaa.gov/pmb/products/hrrr/hrrr.t00z.wrfsfcf00.grib2.shtml); confirmed in the live AWS .idx for 2026-12-22 18Z):
  - `LCDC`, `MCDC` and `HCDC` (low, middle and high cloud layer)
  - `TCDC` (entire atmosphere and boundary-layer cloud)
  - cloud ceiling, cloud base and cloud top HGT and PRES
  - **`AOTK` (aerosol optical thickness, from HRRR-Smoke) and `COLMD` (column smoke mass)**
- **Runs:** hourly. 00, 06, 12 and 18Z run to 48 h, and other cycles to 18 h ([EMC](https://emc.ncep.noaa.gov/emc/pages/numerical_forecast_systems/hrrr.php), [Herbie](https://herbie.readthedocs.io/en/stable/user_guide/background/model-info/hrrr.html)).
- **Latency:** for the 18Z run on 2026-12-22, f00 landed on S3 at 18:53, f06 at 19:00, f18 at 19:14 and f48 at 19:47 UTC, so **about 55 min to 1h50m** (checked directly). That is much faster than HRDPS.
- **Access:** `s3://noaa-hrrr-bdp-pds/hrrr.YYYYMMDD/conus/hrrr.tHHz.wrfsfcfFF.grib2`, with a matching `.idx` file. Use byte-range GETs to fetch only the 4 cloud records plus AOTK (about 5 MB instead of about 160 MB). The archive **runs from 2014-07-30** (checked directly), and there is a Zarr mirror (`hrrrzarr`) and an SNS topic for new files ([AWS registry](https://registry.opendata.aws/noaa-hrrr-pds/)). Herbie wraps all of this ([Herbie](https://github.com/blaylockbk/Herbie)).
- **Smoke history:** AOTK and COLMD exist only since the HRRR-Smoke fields went operational (HRRRv4, believed Dec 2020; **unverified date**). Before that, the smoke features would be missing.
- **Licence:** NOAA open data, with attribution and no implied endorsement ([AWS registry](https://registry.opendata.aws/noaa-hrrr-pds/)).
- **Longevity risk:** RRFS v1 replaced NAM, HREF, SREF and HiresW; NAM stopped around 2026-11-03 ([SCN 26-89](https://www.weather.gov/media/notification/pdf_2026/scn26-89_RRFS_Downstream.pdf), [SCN 26-47](https://www.weather.gov/media/notification/pdf_2026/scn26-47_Retirement_of_NAM_SREF_HREF_HiresW_NAM_MOS.pdf)). **HRRR is not retired yet.** It will be retired in a later RRFS upgrade with no date set ([RRFS Q&A](https://www.weather.gov/media/wrn/calendar/RRFS_REF-Webinar%26RegistrationFormQANotes.pdf)). Open-Meteo already labels HRRR "to be replaced by RRFSv2" ([docs](https://open-meteo.com/en/docs/historical-forecast-api)). Design the ingest so the model source can be swapped.

### B4. ECMWF open data

- **Licence:** CC-BY-4.0 since 1 Oct 2025, when ECMWF became fully open ([ECMWF open data](https://ecmwf.int/en/forecasts/datasets/open-data), [ECMWF news](https://www.ecmwf.int/node/28188)).
- **Fields:** IFS includes `tcc`, `lcc`, `mcc` and `hcc` (param IDs 164, 186, 187, 188), and so does AIFS.
- **Resolution:** IFS at 0.25°, and **also 0.1° since 20 Oct 2026**, released about 2 h after the 0.25° files. AIFS is 0.25° only.
- **Runs:** 00 and 12Z run to 360 h (3-hourly steps up to 144 h). 06 and 18Z run to 144 h.
- **Where to get it:** data.ecmwf.int, AWS, Azure and GCP, or the `ecmwf-opendata` Python client.
- **Archive problem:** open data is a **rolling window of the last 12 runs (about 2–3 days)**. Older data needs a service agreement ([ECMWF open data](https://ecmwf.int/en/forecasts/datasets/open-data)). Historical training data via Open-Meteo goes back to 2017-01-01 for IFS HRES at 9 km and 2024-02-03 for IFS 0.25° ([docs](https://open-meteo.com/en/docs/historical-forecast-api)).

### B5. Open-Meteo

- **Models:** GEM Global, RDPS, HRDPS Continental (2.5 km, 48 h) and HRDPS West 1 km (experimental) ([GEM docs](https://open-meteo.com/en/docs/gem-api)). Also ECMWF, GFS, HRRR, ICON and others.
- **Cloud layers:** `cloud_cover_low`, `cloud_cover_mid` and `cloud_cover_high` are available. For GEM they are **derived, not native**.
- **Historical Forecast API:** it stitches together "the first few hours of each run" into one continuous series, so it is closer to an analysis than to a day-ahead forecast. Coverage: HRRR from 2018-01-01, GFS from 2021-03-23, GEM Regional from 2022-11-23, HRDPS from 2023-03-03, ECMWF HRES from 2017-01-01 ([docs](https://open-meteo.com/en/docs/historical-forecast-api)). For true lead-time forecasts, use the "Single Runs" or "Previous Runs" APIs.
- **Free tier:** 600 calls/min, 5,000/h, 10,000/day and 300,000/month. It is for **non-commercial use only**, and the data is CC BY 4.0 ([terms](https://open-meteo.com/en/terms)).
- **Call weighting:** calls are weighted by number of locations, more than 10 variables, and more than 14 days ([pricing](https://open-meteo.com/en/pricing), [blog](https://openmeteo.substack.com/p/weather-data-for-multiple-locations)). Ray sampling with about 20 points × 4 variables × many cameras gets expensive quickly. Check the weight returned in the response.

### B6. Aerosol / smoke sources

| Source | Field | Resolution / range | Access / licence |
|---|---|---|---|
| HRRR-Smoke | `AOTK`, `COLMD`, near-surface `MASSDEN` | 3 km, up to 48 h, latency under 2 h | AWS, same files as the cloud fields ([inventory](https://www.nco.ncep.noaa.gov/pmb/products/hrrr/hrrr.t00z.wrfsfcf00.grib2.shtml)) |
| ECCC RAQDPS-FW (FireWork) | Wildfire PM2.5, surface and column ("PM2.5-Diff-RAQDPS") | 10 km, 72 h, 00 and 12Z | Datamart and GeoMet ([readme](https://eccc-msc.github.io/open-data/msc-data/nwp_raqdps-fw/readme_raqdps-fw-datamart_en)). Covers Canadian fires better (**unverified** comparison) |
| CAMS global | `aod550` plus component AODs | About 0.4° (**unverified**: inferred from a 44.5 km pixel in [GEE](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_CAMS_NRT)), 5 days, 2 runs a day | Copernicus ADS ([dataset](https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts), [ECMWF](https://www.ecmwf.int/node/37307)). CAMS licence. Some meteorological fields are delayed by 5 days |
| NOAA GEFS-Aerosols | AOT 550 nm (`AOTK`) | 0.25°, 3-hourly | NOMADS ([chem doc](https://nomads.ncep.noaa.gov/txt_descriptions/GFS_Ensemble_Chem_doc.shtml)), ERDDAP mirror ([AOML](https://oceanwatch.aoml.noaa.gov/erddap/griddap/GEFS_Aerosols_bfd8_ee31_ed8b.html)). Known positive bias for organic carbon near fires ([evaluation](https://repository.library.noaa.gov/view/noaa/52625)) |
| NOAA HMS (already used) | Analysed smoke polygons | Observed, not forecast | — |

---

## C. Recommendations, ranked by value per unit of effort

1. **Calibrate before changing data sources (high value, low effort).**
   - Fit isotonic or Platt calibration on a time-ordered holdout (for example, the most recent season), and publish a reliability diagram and Brier score next to AUC.
   - This makes "X% chance" framing honest, which competitors never do.
   - Recalibrate whenever a data source changes.

2. **Add HRRR for the near field, 0–150 km (high value, medium effort).**
   - It has native LCDC, MCDC and HCDC at 3 km, which sharpens the "low cloud blocking the sun" signal that GFS does badly (Sunsethue's experience points the same way: [news](https://sunsethue.com/news/new-model-icon)).
   - It covers every current Ontario camera.
   - Data arrives within 1–2 h, and hourly runs mean the 18Z or even 19–20Z runs can be used for same-evening forecasts.
   - Byte-range .idx downloads keep it to about 5 MB per hour.
   - The **2014+ AWS archive allows a full backfill of all 12k evenings at matched lead times.** No other high-resolution source can do this.
   - Add `AOTK` as a forecast smoke feature (available 2021+) alongside HMS.

3. **Keep GFS for the distant ray, 150–700 km, for now; trial ECMWF IFS later (medium value, medium effort).**
   - Distant samples need layer cloud more than fine resolution, and 0.25° is adequate there.
   - ECMWF has native lcc, mcc and hcc under CC-BY. However, the free archive is only 2–3 days, so training data would have to come from Open-Meteo (HRES from 2017) or from logging live runs going forward.
   - Start logging ECMWF features nightly now, so that a matched training set exists in 6–12 months.

4. **Use HRDPS as an extra feature, not a replacement (low to medium value, medium effort).**
   - The only native cloud field on Datamart is total cloud (TCDC). Layers have to be derived from RH, either in your own code or through Open-Meteo's Sundqvist method.
   - Latency is about 3 h, and there is no long archive.
   - It is worth considering only for cameras or rays north of HRRR's edge (about 52N), or as a "second opinion" feature trained on 2023+ data from Open-Meteo.

5. **Build a cheap uncertainty signal (medium value, low effort).**
   - Following Sunsethue ([whitepaper](https://sunsethue.com/whitepaper)), compute run-to-run spread (the last 3–4 HRRR or GFS runs valid at the same sunset) and spatial variance along the ray.
   - Show it as a confidence label, and optionally feed it into the model.

6. **Benchmark against Sunsethue (medium value, low effort).**
   - Its API is free for personal use up to 1,000 credits/day ([FAQ](https://sunsethue.com/faq)). Check the ToS before storing results (**unverified** whether that is allowed).
   - Log nightly scores for the camera locations, and compute their AUC against the webcam labels. This tells you whether Golden Hour beats the best documented physical model.

7. **UI improvements (medium value, low effort):**
   - run and generated timestamps, plus a stale-data banner
   - a one-line reason built from the top features
   - an azimuth arrow and the viewing window
   - a map with favourites
   - a public track-record page using the existing webcam labels

### Pitfalls

- **Training/serving skew.** The RF+GBM learned the distributions of GFS LCDC, MCDC and HCDC. HRRR, ECMWF and RH-derived HRDPS layers have different definitions and biases: HRRR layers come from model hydrometeors and cloud fraction, Open-Meteo GEM layers from RH ([GEM docs](https://open-meteo.com/en/docs/gem-api)), and Windy notes that layer boundaries depend on the model and pressure levels ([community](https://community.windy.com/topic/17948/how-does-ecmwf-or-gfs-separate-in-cloud-layers-their-total-cloud-cover/3)). **Never swap a feature's source at inference without retraining on historical data from that same source.** Keep source-specific feature columns (for example `hrrr_lcdc_near`, `gfs_hcdc_far`) instead of overwriting `lcdc`.
- **Lead-time mismatch.** Open-Meteo's Historical Forecast API stitches the *first hours* of each run, which is near-analysis quality ([docs](https://open-meteo.com/en/docs/historical-forecast-api)). Training on that and then serving 6–30 h forecasts will inflate offline AUC. Train with the same lead time you serve: use HRRR f03–f30 from AWS, or Open-Meteo's single-run or previous-run endpoints.
- **Mixed coverage.** Rays that leave the HRRR domain, and pre-2021 evenings without AOTK, create systematically missing features. Use explicit missing-value indicators, or a GFS fallback with a "source" flag. Don't silently fill those values.
- **Uneven archives.** You can train on HRRR back to 2014, but ECMWF and HRDPS cannot be backfilled at forecast lead times for free. Mixing them shrinks the training set to the overlapping period.
- **Platform churn.**
  - NAM has already been retired, and HRRR will eventually be replaced by RRFS ([RRFS Q&A](https://www.weather.gov/media/wrn/calendar/RRFS_REF-Webinar%26RegistrationFormQANotes.pdf)).
  - ECCC changed its Datamart layout in 2024 ([dd_info](https://comm.collab.science.gc.ca/mailman3/hyperkitty/list/dd_info@comm.collab.science.gc.ca/2025/9/)) and uses different variable names across models (`TCDC` for HRDPS, `TotalCloudCover` for RDPS and GDPS; checked directly).
  - Wrap each source behind a small adapter and add a nightly health check.
- **Licences and attribution.**
  - Credit ECCC (End-use Licence / OGL-Canada), ECMWF (CC-BY-4.0, with the attribution sentence) and Open-Meteo (CC BY 4.0, non-commercial free tier).
  - NOAA data must not be presented as unaltered or NOAA-endorsed.
  - ECCC asks automated clients to use AMQP rather than repeated polling ([usage policy](https://eccc-msc.github.io/open-data/usage-policy/readme_en)).
