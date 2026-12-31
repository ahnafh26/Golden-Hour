# Golden Hour vs. Sunsethue

Both forecasts for our webcam locations, made within 2 hours of each other, scored against what the
cameras saw (same labels as the rest of the evaluation). ROC-AUC: 0.5 = coin flip. The interval is a
95% bootstrap over evenings for (our AUC - Sunsethue AUC); if it includes 0 there is no clear winner.
Sunsethue's score is a 0-1 quality index, not a probability, so only ranking (AUC) is compared.

Updated 2026-12-31. Comparison started 2026-12-26.

| Forecast for | Camera-evenings (good) | Golden Hour | Sunsethue | Difference, 95% interval |
|---|---|---|---|---|
| tonight | 21 (3) | 0.55 | 0.52 | - |
| tomorrow | 42 (16) | 0.87 | 0.81 | - |
| in 2 days | 32 (13) | 0.70 | 0.56 | - |

Limits: only our 16 camera spots, mostly over open water and all in the Great Lakes region; the
labels are our own (webcam frames graded by Claude Haiku or colour), not Sunsethue's definition of
quality; winter evenings only until the comparison has run through other seasons.

Comparison forecasts from [Sunsethue](https://sunsethue.com/), used for non-commercial comparison.
