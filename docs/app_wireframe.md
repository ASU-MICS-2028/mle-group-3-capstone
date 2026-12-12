# App wireframe — AirWatch Accra (task P4)

Owner: Eric (Problem lead) · Reviewer: Kobina · Status: the first sketch, kept to show how the app
started. The built app now runs the saved model on real data; how to use it is in `docs/user_guide.md`.

## The one screen

```
┌──────────────────────────────────────────────────────────┐
│ AirWatch Accra                                           │
│ Tomorrow's air quality at your nearest sensor            │
│ ┌──────────────────────────────────────────────────────┐ │
│ │ ⚠ Demo mode: made-up numbers (only until real data)  │ │
│ └──────────────────────────────────────────────────────┘ │
│ Choose the sensor nearest your school   [ Site ▾ ]       │
│ ┃ Saturday 28 November · Site                          │ │
│ ┃ WARNING: UNHEALTHY AIR LIKELY   (or LIKELY SAFE /    │ │
│ ┃                                  NO PREDICTION TODAY)│ │
│ ┃ What to do tomorrow, in one sentence                 │ │
│ How we worked this out                                   │
│   Today's average: 41.2 µg/m³ · warning line: 35         │
│   Method: simple rule (later: the trained model + chance)│
│   [ 14-day line chart with dashed 35 line ]              │
│ ▸ What do these words mean?                              │
│ Advice only, not an official Ghana EPA alert.            │
└──────────────────────────────────────────────────────────┘
```

## How it connects

`app/app.py` → `src/predict.py` (`predict_next_day`) → today the naive rule; later the
Modelling lead's saved model. The app reads `config.DAILY_PM25_FILE` (written by the Data
lead's code) and falls back to labelled demo data until that file exists.

## Design choices to justify in the report

| Choice | Built as | Why |
|---|---|---|
| Three states, not two | Warning / Likely safe / No prediction | Every input is built from today's readings. With too few hours before 18:00 the model would be guessing from the training median, and a confident-looking guess is worse than saying "no prediction". |
| Advice sentence under the headline | One action per state | A head needs a decision, not a micrograms figure. One plain action per state (move PE indoors, or carry on) is what they act on. |
| "How sure" | Shown once the model gives a probability | The yes/no hides how close the call was. The chance lets a head treat a 45% "likely safe" differently from a 3% one. |
| Plain-language glossary | Folded away by default | Terms like PM2.5 and µg/m³ need explaining once, but most visits are a quick check, so the glossary stays out of the way. |
| "Advice only" footer | Always shown | Low-cost sensors are not compliance monitors and the EPA is the official source of air alerts, so every page says it is advice and links to the limits (`docs/regulatory.md`). |

## Still to do
- Confirm the advice wording with a real teacher or school head (task P3).
- Show the model's probability ("how sure") once the Modelling lead's model is ready (task P6).
