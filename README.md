# RightFlight

Flight convenience matcher — ranks itineraries by price, duration, friction, reliability, and alliance fit.

**Stack:** React (Vite + TypeScript + Tailwind) frontend · FastAPI backend · Duffel live fares · Gemini schedule verification
<img width="1465" height="770" alt="image" src="https://github.com/user-attachments/assets/cdc79319-5b04-43c5-bfe9-a9569f366229" />

## Features

- City/airport search with place autocomplete (Duffel Places API)
- Live estimated fares from Duffel, matched to verified flight numbers
- Multi-criteria convenience scoring with traveler profiles
- Google Flights verify links pre-filled with your route and dates

## Setup

### 1. Clone and install

```bash
git clone <your-repo-url>
cd rightflight

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd frontend && npm install && cd ..
```

### 2. Environment variables

```bash
cp .env.example .env
```

Edit `.env`:

| Variable | Required | Description |
|----------|----------|-------------|
| `DUFFEL_API_KEY` | Yes (for live fares) | From [Duffel Dashboard](https://app.duffel.com/) |
| `GEMINI_API_KEY` | Yes (for flight numbers) | From [Google AI Studio](https://aistudio.google.com/) |

**Never commit `.env`** — it is gitignored.

### 3. Run

```bash
# Terminal 1 — API
source .venv/bin/activate
uvicorn backend.main:app --reload --port 8000

# Terminal 2 — UI
cd frontend && npm run dev
```

Open http://127.0.0.1:5173

## API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health check |
| `/api/places?q=` | GET | City/airport autocomplete |
| `/api/search` | POST | Search and rank flights |
| `/api/intents` | GET | Traveler profile options |

Example search:

```bash
curl -X POST http://127.0.0.1:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "origin": "JFK",
    "destination": "SFO",
    "depart_date": "2026-06-30",
    "return_date": "2026-07-07",
    "intent": "default"
  }'
```

## Project structure

```
backend/          FastAPI app
frontend/         React UI
flight_matcher.py Scoring engine
duffel_search.py  Live fare search
gemini_search.py  Schedule research
flight_merge.py   Merge schedules + prices
google_flights.py Google Flights deep links
```

## Notes

- Duffel **test** tokens return sandbox inventory; activate live mode for production fares.
- Prices in the app are **estimates** — use **Verify on Google Flights** before booking.
