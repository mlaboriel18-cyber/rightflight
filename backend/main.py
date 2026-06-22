"""RightFlight API — flight search and convenience scoring."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any, Optional

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from flight_matcher import (
    INTENT_OPTIONS,
    calculate_convenience_score,
    generate_weights,
    get_sample_flights,
)
from duffel_search import resolve_duffel_key, search_flights_with_duffel, suggest_places
from flight_merge import merge_schedules_with_duffel_prices
from gemini_search import resolve_api_key, search_flights_with_gemini
from google_flights import build_google_flights_url

load_dotenv()

app = FastAPI(title="RightFlight API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    origin: str = Field(..., min_length=3, max_length=3)
    destination: str = Field(..., min_length=3, max_length=3)
    origin_label: Optional[str] = None
    destination_label: Optional[str] = None
    depart_date: date
    return_date: Optional[date] = None
    loyalty_program: Optional[str] = None
    intent: str = "default"


def _row_to_dict(row: pd.Series) -> dict[str, Any]:
    data: dict[str, Any] = {
        "flight_id": str(row["flight_id"]),
        "carrier": str(row["carrier"]),
        "price": float(row["price"]),
        "duration_hours": float(row["duration_hours"]),
        "friction_index": float(row["friction_index"]),
        "on_time_performance": float(row["on_time_performance"]),
        "alliance_affinity": int(row["alliance_affinity"]),
        "convenience_score": round(float(row["convenience_score"]), 4),
    }
    for optional in ("stops", "depart_time", "origin", "destination", "via"):
        if optional in row.index and pd.notna(row[optional]):
            if optional in ("stops",):
                data[optional] = int(row[optional])
            else:
                data[optional] = str(row[optional])
    if "segment_flight_ids" in row.index:
        raw = row["segment_flight_ids"]
        if isinstance(raw, list):
            data["segment_flight_ids"] = [str(x) for x in raw]
        elif pd.notna(raw):
            data["segment_flight_ids"] = [str(raw)]
    for util in ("u_price", "u_duration", "u_friction", "u_reliability", "u_affinity"):
        if util in row.index:
            data[util] = round(float(row[util]), 4)
    return data


def _sanitize_notes(notes: str | None) -> str | None:
    if not notes:
        return None
    blocked = ("gemini", "google search", "model", "llm", "generated")
    lower = notes.lower()
    if any(re.search(rf"\b{re.escape(term)}\b", lower) for term in blocked):
        return "Fares and schedules reflect current market estimates for your route."
    if re.search(r"\bai\b", lower):
        return "Fares and schedules reflect current market estimates for your route."
    return notes


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": "RightFlight API",
        "message": "Use the React app at http://127.0.0.1:5173 — not this URL.",
        "health": "/api/health",
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "name": "RightFlight"}


@app.get("/api/intents")
def list_intents() -> list[dict[str, str]]:
    return [
        {"label": label, "value": value} for label, value in INTENT_OPTIONS.items()
    ]


@app.get("/api/places")
def list_places(q: str = "") -> list[dict[str, Any]]:
    cleaned = q.strip()
    if len(cleaned) < 2:
        return []

    if not resolve_duffel_key():
        raise HTTPException(
            status_code=503,
            detail="Place search requires DUFFEL_API_KEY in .env.",
        )

    try:
        return suggest_places(cleaned)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Could not load place suggestions. Try again shortly.",
        ) from exc


@app.post("/api/search")
def search_flights(body: SearchRequest) -> dict[str, Any]:
    origin = body.origin.strip().upper()
    destination = body.destination.strip().upper()

    if origin == destination:
        raise HTTPException(status_code=400, detail="Origin and destination must differ.")

    valid_intents = set(INTENT_OPTIONS.values())
    if body.intent not in valid_intents:
        raise HTTPException(status_code=400, detail="Invalid traveler profile.")

    google_flights_url = build_google_flights_url(
        origin, destination, body.depart_date, body.return_date
    )

    source = "sample"
    flights_df = None
    search_errors: list[str] = []

    loyalty = (body.loyalty_program or "").strip() or None

    if resolve_duffel_key():
        try:
            if resolve_api_key():
                with ThreadPoolExecutor(max_workers=2) as pool:
                    duffel_future = pool.submit(
                        search_flights_with_duffel,
                        origin=origin,
                        destination=destination,
                        depart_date=body.depart_date,
                        return_date=body.return_date,
                        loyalty_program=loyalty,
                    )
                    schedule_future = pool.submit(
                        search_flights_with_gemini,
                        origin=origin,
                        destination=destination,
                        depart_date=body.depart_date,
                        return_date=body.return_date,
                        loyalty_program=loyalty,
                    )
                    duffel_df = duffel_future.result()
                    try:
                        schedule_df = schedule_future.result()
                        flights_df = merge_schedules_with_duffel_prices(
                            schedule_df, duffel_df
                        )
                    except Exception as exc:
                        search_errors.append(f"schedules: {exc}")
                        flights_df = duffel_df
                        flights_df.attrs["search_notes"] = (
                            "Live fares shown; flight numbers may not match published schedules."
                        )
            else:
                flights_df = search_flights_with_duffel(
                    origin=origin,
                    destination=destination,
                    depart_date=body.depart_date,
                    return_date=body.return_date,
                    loyalty_program=loyalty,
                )
            source = "duffel"
        except Exception as exc:
            search_errors.append(f"duffel: {exc}")

    if flights_df is None and resolve_api_key() and not resolve_duffel_key():
        try:
            flights_df = search_flights_with_gemini(
                origin=origin,
                destination=destination,
                depart_date=body.depart_date,
                return_date=body.return_date,
                loyalty_program=loyalty,
            )
            source = "gemini"
        except Exception as exc:
            search_errors.append(f"gemini: {exc}")

    if flights_df is None:
        if resolve_duffel_key() or resolve_api_key():
            raise HTTPException(
                status_code=503,
                detail=(
                    "Flight search is temporarily unavailable. "
                    "Please try again in a moment or use Google Flights."
                ),
            ) from (Exception("; ".join(search_errors)) if search_errors else None)
        flights_df = get_sample_flights(origin, destination)
        source = "sample"

    ranked = calculate_convenience_score(flights_df, intent=body.intent)
    weights = generate_weights(body.intent)
    flights = [_row_to_dict(row) for _, row in ranked.iterrows()]
    notes = _sanitize_notes(flights_df.attrs.get("search_notes"))

    origin_label = (body.origin_label or origin).strip()
    destination_label = (body.destination_label or destination).strip()

    return {
        "route": f"{origin_label} → {destination_label}",
        "google_flights_url": google_flights_url,
        "weights": weights,
        "flights": flights,
        "top_pick": flights[0] if flights else None,
        "source": source,
        "notes": notes,
    }
