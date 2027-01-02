# Glucose Simulator

Predicts how my blood glucose will change 60 minutes after a meal, using a model trained on my own continuous glucose monitor (CGM), meal and gym data.

**Awareness tool only. Not for insulin dosing or medical decisions.**

## Live demo

https://glucose-sim.onrender.com

Enter a meal (carbs, protein, fat), your current glucose and a few timing details, and the app predicts the change in mg/dL after 60 minutes. API docs are at https://glucose-sim.onrender.com/docs.

The free server sleeps when nobody uses it, so the first load can take about a minute.

## How it works

```
Browser (HTML form) ──POST /predict (JSON)──▶ FastAPI
                                                │
                                   Pydantic checks the 9 inputs
                                                │
                                   Drift + meal model (scikit-learn)   
                                                │
                                   SQLAlchemy saves the prediction ──▶ Postgres (Neon)
                                                │
Browser ◀────────── {"change_60": 54.1} ────────┘
```

- **API:** FastAPI with Pydantic validation; bad input gets a 422 error.
- **Model:** scikit-learn, in two parts. A drift model learns from every glucose reading where my glucose usually goes next, then a food effect (average of Ridge regression and trees) adds the rise from eating. No food means no food effect, and more food never lowers the prediction. Trained once and saved with joblib.
- **Database:** Postgres hosted on Neon, accessed through SQLAlchemy's ORM. Every prediction is saved with a timestamp.
- **Container:** Docker image with only the runtime dependencies (`requirements-api.txt`).
- **CI:** GitHub Actions runs the test suite on every push.
- **Hosting:** Render builds the Docker image from this repo and redeploys on every push to `main`.

### Model inputs

| Input | Meaning |
|---|---|
| `carbs_g`, `protein_g`, `fat_g` | Meal macros in grams |
| `glucose_at_meal` | Glucose when eating (mg/dL) |
| `trend_30` | Glucose change over the 30 minutes before the meal |
| `hour` | Hour of day (0-23) |
| `mins_since_last_meal` | Minutes since the previous meal (capped at 360) |
| `mins_since_workout` | Minutes since the last workout (capped at 360) |
| `workout_after` | Whether a workout follows the meal |

## Data

- **Glucose:** FreeStyle Libre 3 CGM exports (readings every 5 minutes), June to December 2026.
- **Meals:** meal logs extracted from two chat exports, with real message times, macros and a trust flag. Meals with doubtful times are left out.
- **Workouts:** university gym check-in times, plus summer gym days.

The raw data is personal and is **not** in this repo. Cleaning steps included removing sensor artifacts (false lows near a failing sensor), fixing daylight-saving duplicates, and correcting readings recorded in Spain time during a trip.

## Model results

| Method | Average miss at 60 minutes |
|---|---|
| Guessing my average change | 33 mg/dL |
| This model | 22 mg/dL |

Tested on 235 meals with time-ordered splits, so the model is always scored on meals that come after the ones it learned from. A few meal times were corrected using the glucose curve, which makes the score look slightly better than it would otherwise.

**Known limit:** it underestimates big spikes. Meals that really raised my glucose by about 108 mg/dL were predicted at about 46.

## Run it locally

Clone the repo:

```
git clone https://github.com/zicolounes/glucose-sim.git
cd glucose-sim
```

Create and activate a virtual environment (Windows PowerShell):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install the dependencies:

```
pip install -r requirements.txt
```

Start the API, then open http://127.0.0.1:8000:

```
uvicorn api.main:app --reload
```

Without a `DATABASE_URL` environment variable, the app uses a local SQLite file (`test.db`). To use Postgres, put `DATABASE_URL=postgresql://...` in a `.env` file (never commit it).

Run the tests:

```
python -m pytest
```

Or run it with Docker:

```
docker build -t glucose-api .
docker run -p 8000:8000 glucose-api
```
