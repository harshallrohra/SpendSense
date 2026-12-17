# SpendSense

A small personal-finance app: it **categorises bank transactions** with a machine-learning model,
**flags unusual spends**, and **warns when cash is running low** before the next income. Built with
FastAPI, scikit-learn, PostgreSQL and React, packaged with Docker and tested in CI.

## What it does

| Endpoint | What it does |
|---|---|
| `POST /transactions` | Add a spend; the model picks its category and says whether it is unusual |
| `GET /transactions` | List spends, optionally by category |
| `PUT /transactions/{id}/category` | Correct a category; the fix is remembered for that merchant |
| `GET /insights/summary` | Total spend and share per category |
| `GET /insights/unusual` | Spends that are unusually high for their category |
| `POST /insights/cash-flow-risk` | How many days the balance lasts at the current spend rate |

```bash
curl -X POST localhost:8000/transactions -H 'content-type: application/json' \
  -d '{"date": "2025-06-01", "description": "UPI/SWIGGY CHENNAI 482913", "amount": 350}'
# {"id":1,"date":"2025-06-01","description":"UPI/SWIGGY CHENNAI 482913","amount":350.0,
#  "category":"food","source":"model","unusual":false}
```

## How it works

- **Categoriser** (`spendsense/ml/categorizer.py`): descriptions are cleaned of payment noise
  (UPI/POS prefixes, reference numbers), then word and character n-gram TF-IDF features feed a
  logistic regression.
- **Unusual spends** (`spendsense/ml/anomaly.py`): each amount is compared with its own category
  using a robust z-score (median and MAD), so ₹5,000 is normal for shopping but flagged for food,
  and past anomalies do not inflate the baseline.
- **Cash-flow risk** (`spendsense/ml/risk.py`): projects the balance with the last 30 days' average
  daily spend and compares the days it lasts with the days to the next income.
- **Corrections** (`PUT /transactions/{id}/category`): a user's fix is stored per merchant and wins
  over the model from then on.

- **Storage** (`spendsense/db.py`): PostgreSQL with a connection pool when `DATABASE_URL` is set, otherwise a
  local SQLite file, so the project runs without any setup. A correction writes to two tables in one transaction.
- **Web page** (`web/`): React, built with Vite and served by FastAPI. It adds spends, corrects categories, lists
  unusual spends and checks cash-flow risk.

## Load test

With 50 concurrent users on SQLite, throughput went from **19 to 394 requests per second** and failed requests from
6 to 0. The fixes: one connection per thread, filters and indexes in SQL, and recomputing the cached baselines in one
thread instead of all of them at once. Every step, and a PostgreSQL comparison, is in [bench/RESULTS.md](bench/RESULTS.md).

The baseline cache lives in memory, so run one server process; several processes would need a shared cache.

## Results, honestly

Trained on 3,000 generated transactions (`data/generate.py`; real statements are private):

- **100% accuracy** on a held-out 20% split. This is easy because those merchants were seen in training.
- **~30% accuracy on merchants the model has never seen** (one held out per category). A model that
  only sees short merchant names cannot know that "RAPIDO" is transport. This is why user corrections
  exist; better fixes would be a merchant-category lookup or training on real labelled data.

## Run it

```bash
pip install -r requirements.txt
python data/generate.py && python -m spendsense.ml.train   # dataset + model
(cd web && npm ci && npm run build)                       # web page (optional)
uvicorn spendsense.api:app --reload                       # http://localhost:8000, API docs at /docs
python -m pytest -q
```

To use PostgreSQL, set `DATABASE_URL`. To run the API tests on PostgreSQL too, set `TEST_DATABASE_URL`
(its tables are emptied, so point it at a test database).

With Docker, which builds everything:

```bash
docker build -t spendsense . && docker run -p 8000:8000 spendsense
```

`render.yaml` deploys the same image to Render. It sets `SPENDSENSE_DEMO=1`, which **replaces all data with generated
spends at every start** and caps the number of rows, so never point it at a database you want to keep.

## Layout

```
spendsense/api.py        REST API (FastAPI)
spendsense/db.py         PostgreSQL / SQLite storage
spendsense/demo.py       public demo mode
spendsense/schemas.py    request/response validation (Pydantic)
spendsense/ml/           categoriser, anomaly detection, cash-flow risk, training script
data/generate.py         synthetic transaction generator
web/                     React page
bench/                   Locust load test and results
tests/                   API and ML tests
```
