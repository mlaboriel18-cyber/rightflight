"""Flight inventory via Gemini (google-genai) with Google Search grounding."""

from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from typing import Optional

import pandas as pd
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

MODEL_ID = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

MODEL_FALLBACK_CHAIN = [
    MODEL_ID,
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-flash-lite",
    "gemini-1.5-flash",
]

RETRY_DELAYS_SEC = (2, 5, 10)
MAX_RETRIES_PER_MODEL = len(RETRY_DELAYS_SEC)

_RETRYABLE_MARKERS = (
    "503",
    "429",
    "500",
    "502",
    "504",
    "UNAVAILABLE",
    "RESOURCE_EXHAUSTED",
    "HIGH DEMAND",
    "OVERLOADED",
    "RATE LIMIT",
    "TRY AGAIN",
)


class FlightOption(BaseModel):
    flight_id: str = Field(
        description=(
            "Nonstop: one verified number (e.g. B6-615). "
            "Connecting: BOTH segment numbers joined with ' · ' (e.g. DL-669 · DL-675). "
            "Never use placeholders like DL-JFK-SFO-1STOP or AA-XXX."
        )
    )
    carrier: str = Field(description="Marketing airline name (or primary carrier for connections)")
    origin: str = Field(description="Departure airport IATA code")
    destination: str = Field(description="Final arrival airport IATA code")
    via: Optional[str] = Field(
        default=None,
        description="Connection hub IATA code when stops>=1, e.g. ATL or ORD",
    )
    segment_flight_ids: Optional[list[str]] = Field(
        default=None,
        description="Each marketing segment in order, e.g. ['DL-669', 'DL-675'] for 1-stop",
    )
    price: float = Field(description="Estimated total fare in USD for the trip")
    duration_hours: float = Field(description="Total elapsed time in hours")
    friction_index: float = Field(
        description="0 = nonstop; higher = more layovers, airport changes, long connections"
    )
    on_time_performance: float = Field(
        description="Historic on-time rate as decimal 0-1 for this carrier/route"
    )
    alliance_affinity: int = Field(
        description="1 if likely on user's preferred alliance, else 0"
    )
    stops: int = Field(description="Number of stops (0 = nonstop)")
    depart_time: str = Field(description="Local departure time from origin, e.g. 08:30")


class FlightSearchResponse(BaseModel):
    flights: list[FlightOption] = Field(
        min_length=4,
        max_length=10,
        description="Real itineraries verified for the requested route and date",
    )
    search_notes: str = Field(
        description="Brief note on schedule sources (e.g. airline timetables, Google Flights)"
    )


def resolve_api_key(explicit: Optional[str] = None) -> str:
    if explicit:
        return explicit.strip()
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    try:
        import streamlit as st

        return st.secrets.get("GEMINI_API_KEY", "").strip()
    except Exception:
        return ""


def _unique_models() -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for model in MODEL_FALLBACK_CHAIN:
        if model and model not in seen:
            seen.add(model)
            ordered.append(model)
    return ordered


def _is_retryable(exc: Exception) -> bool:
    message = str(exc).upper()
    return any(marker in message for marker in _RETRYABLE_MARKERS)


def _trip_label(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
) -> str:
    trip = f"{origin} → {destination}, depart {depart_date.isoformat()}"
    if return_date:
        trip += f", return {return_date.isoformat()}"
    return trip


def _build_research_prompt(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
) -> str:
    trip = _trip_label(origin, destination, depart_date, return_date)
    date_str = depart_date.strftime("%B %d, %Y")

    return f"""You are an aviation schedule researcher. Use Google Search to find REAL commercial
flights for this exact trip:

{trip}

Search queries to run (adapt as needed):
- "flights {origin} to {destination} {date_str}"
- "Google Flights {origin} {destination} {depart_date.isoformat()}"
- "{origin} {destination} nonstop flight numbers {date_str}"
- "{origin} to {destination} AA flight number {date_str}"
- "{origin} to {destination} JetBlue flight number {date_str}"
- site:google.com/travel/flights {origin} {destination}

Requirements:
1. List ONLY flights that operate {origin} → {destination} on or near {depart_date.isoformat()}.
2. For each itinerary include: airline name, ALL flight number(s) for every segment,
   connection airport (via) if applicable, local departure time from {origin},
   nonstop or connection details, approximate duration, and typical fare in USD.
3. Include a mix of nonstop and connecting options from carriers that actually serve this market
   (e.g. JFK-SFO: JetBlue, Delta, United, American — verify with search).
4. For 1-stop itineraries list BOTH legs with real numbers (e.g. DL669 JFK-ATL + DL675 ATL-SFO).
5. Do NOT use flight numbers from other city pairs (e.g. do not list DL401 if it operates DFW-ATL
   rather than {origin}-{destination}).
6. Never use placeholder flight IDs (no XXX, no ROUTE-1STOP labels).
7. If a flight number cannot be verified, omit that itinerary.

Output a detailed research list of 6–10 verified options with sources when possible."""


def _build_structure_prompt(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
    loyalty_program: Optional[str],
    research_text: str,
) -> str:
    trip = _trip_label(origin, destination, depart_date, return_date)
    loyalty = (
        f"User loyalty: {loyalty_program}. Set alliance_affinity=1 for matching carriers."
        if loyalty_program
        else "No loyalty program: set alliance_affinity=0 for all flights."
    )

    return f"""Convert the verified flight research below into structured JSON for:

{trip}

{loyalty}

RESEARCH (only use flights from this list):
---
{research_text}
---

Rules:
- Every row MUST use verified flight numbers from the research for {origin} → {destination}.
- Set origin="{origin}" and destination="{destination}" on every row.
- Nonstop (stops=0): flight_id is a single number, e.g. "B6-615".
- Connecting (stops≥1): flight_id MUST list ALL segments joined with " · ", e.g. "DL-669 · DL-675".
  Also set segment_flight_ids=["DL-669","DL-675"] and via=hub airport code.
- NEVER use placeholders like "DL-JFK-SFO-1STOP", "AA-XXX", or "UA-XXX".
- Do NOT invent flight numbers not present in the research.
- Prices/durations should match the research; use reasonable estimates if a fare is missing.
- friction_index: 0 nonstop, ~1 short layover, ~2–3 long layover, 4+ complex connections.
- Return 6–8 diverse options when available."""


def _build_single_call_prompt(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
    loyalty_program: Optional[str],
) -> str:
    trip = _trip_label(origin, destination, depart_date, return_date)
    date_str = depart_date.strftime("%B %d, %Y")
    loyalty = (
        f"User loyalty: {loyalty_program}. Set alliance_affinity=1 for matching carriers."
        if loyalty_program
        else "No loyalty program: set alliance_affinity=0 for all flights."
    )

    return f"""Use Google Search to find REAL flights for {trip}.

Search: "flights {origin} to {destination} {date_str}" and Google Flights results.

{loyalty}

CRITICAL: Each flight_id MUST use real flight numbers for {origin} → {destination}.
- Nonstop: one number (e.g. B6-615).
- 1-stop: BOTH segments in flight_id joined with " · " (e.g. DL-669 · DL-675), plus segment_flight_ids and via.
Never use placeholders (XXX, ROUTE-1STOP) or numbers from other routes.
Set origin="{origin}" and destination="{destination}" on every row.

Return 6–8 verified itineraries with realistic prices, times, and stops."""


def _normalize_single_flight_id(flight_id: str) -> str:
    cleaned = flight_id.strip().upper().replace(" ", "")
    match = re.match(r"^([A-Z0-9]{2})-?(\d{1,4}[A-Z]?)$", cleaned)
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    return cleaned


def _is_placeholder_flight_id(flight_id: str) -> bool:
    upper = flight_id.upper()
    if "XXX" in upper or "1STOP" in upper or "ROUTE" in upper:
        return True
    if re.search(r"-[A-Z]{3}-[A-Z]{3}", upper):
        return True
    return False


def _normalize_flight_id(flight_id: str) -> str:
    parts = re.split(r"\s*[·+/|,]\s*", flight_id.strip())
    if len(parts) > 1:
        normalized = [_normalize_single_flight_id(p) for p in parts if p.strip()]
        return " · ".join(normalized)
    return _normalize_single_flight_id(flight_id)


def _finalize_flight_row(row: dict) -> dict:
    segments = row.get("segment_flight_ids") or []
    if isinstance(segments, list) and len(segments) > 1:
        normalized = [_normalize_single_flight_id(str(s)) for s in segments]
        row["flight_id"] = " · ".join(normalized)
        row["segment_flight_ids"] = normalized
    else:
        row["flight_id"] = _normalize_flight_id(str(row.get("flight_id", "")))
    if row.get("via"):
        row["via"] = str(row["via"]).upper().strip()
    primary = str(row["flight_id"]).split(" · ")[0]
    if "-" in primary:
        row["carrier_iata"] = primary.split("-", 1)[0].upper()
    return row


def _validate_flights_df(
    df: pd.DataFrame,
    origin: str,
    destination: str,
) -> pd.DataFrame:
    origin = origin.upper()
    destination = destination.upper()

    if df.empty:
        return df

    if "origin" in df.columns:
        df["origin"] = df["origin"].astype(str).str.upper().str.strip()
        df = df[df["origin"] == origin]
    if "destination" in df.columns:
        df["destination"] = df["destination"].astype(str).str.upper().str.strip()
        df = df[df["destination"] == destination]

    records = [_finalize_flight_row(r) for r in df.to_dict("records")]
    df = pd.DataFrame(records)

    df = df[~df["flight_id"].map(_is_placeholder_flight_id)]
    df = df.drop_duplicates(subset=["flight_id"], keep="first")

    return df.reset_index(drop=True)


def _generate_with_retries(
    client: genai.Client,
    model: str,
    prompt: str,
    *,
    use_search: bool,
    response_schema: type | None = None,
    temperature: float = 0.2,
) -> types.GenerateContentResponse:
    config_kwargs: dict = {"temperature": temperature}
    if response_schema:
        config_kwargs["response_mime_type"] = "application/json"
        config_kwargs["response_schema"] = response_schema
    if use_search:
        config_kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]

    last_exc: Optional[Exception] = None
    for attempt in range(MAX_RETRIES_PER_MODEL):
        try:
            return client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
        except Exception as exc:
            last_exc = exc
            if not _is_retryable(exc) or attempt >= MAX_RETRIES_PER_MODEL - 1:
                raise
            time.sleep(RETRY_DELAYS_SEC[attempt])

    raise RuntimeError(f"Gemini request failed after retries: {last_exc}")


def _research_route(
    client: genai.Client,
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
) -> tuple[str, str]:
    prompt = _build_research_prompt(origin, destination, depart_date, return_date)
    errors: list[str] = []

    for model in _unique_models():
        try:
            response = _generate_with_retries(
                client,
                model,
                prompt,
                use_search=True,
                temperature=0.1,
            )
            text = (response.text or "").strip()
            if len(text) >= 200:
                return text, model
            errors.append(f"{model}: research too short")
        except Exception as exc:
            errors.append(f"{model}: {exc}")

    raise RuntimeError(
        "Could not research real schedules for this route. "
        + "; ".join(errors[-3:])
    )


def _structure_from_research(
    client: genai.Client,
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
    loyalty_program: Optional[str],
    research_text: str,
    preferred_model: Optional[str] = None,
) -> tuple[FlightSearchResponse, str]:
    prompt = _build_structure_prompt(
        origin, destination, depart_date, return_date, loyalty_program, research_text
    )
    models = [preferred_model] + _unique_models() if preferred_model else _unique_models()
    seen: set[str] = set()
    errors: list[str] = []

    for model in models:
        if not model or model in seen:
            continue
        seen.add(model)
        try:
            response = _generate_with_retries(
                client,
                model,
                prompt,
                use_search=False,
                response_schema=FlightSearchResponse,
                temperature=0.0,
            )
            parsed = response.parsed
            if parsed is None:
                raw = (response.text or "").strip()
                parsed = FlightSearchResponse.model_validate(json.loads(raw))
            if len(parsed.flights) >= 4:
                return parsed, model
            errors.append(f"{model}: too few flights")
        except Exception as exc:
            errors.append(f"{model}: {exc}")

    raise RuntimeError("Could not structure flight results: " + "; ".join(errors[-3:]))


def _single_call_search(
    client: genai.Client,
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date],
    loyalty_program: Optional[str],
) -> tuple[FlightSearchResponse, str]:
    prompt = _build_single_call_prompt(
        origin, destination, depart_date, return_date, loyalty_program
    )
    errors: list[str] = []

    for model in _unique_models():
        for use_search in (True, False):
            try:
                response = _generate_with_retries(
                    client,
                    model,
                    prompt,
                    use_search=use_search,
                    response_schema=FlightSearchResponse,
                    temperature=0.1 if use_search else 0.0,
                )
                parsed = response.parsed
                if parsed is None:
                    raw = (response.text or "").strip()
                    parsed = FlightSearchResponse.model_validate(json.loads(raw))
                return parsed, model
            except Exception as exc:
                if _is_retryable(exc):
                    errors.append(f"{model}: busy")
                    continue
                errors.append(f"{model}: {exc}")
                if not use_search:
                    break

    raise RuntimeError(
        "Flight search failed. " + "; ".join(errors[-4:] if errors else ["unknown"])
    )


def search_flights_with_gemini(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date] = None,
    loyalty_program: Optional[str] = None,
    api_key: Optional[str] = None,
) -> pd.DataFrame:
    """Research real route schedules via Gemini + Google Search, then structure results."""
    key = resolve_api_key(api_key)
    if not key:
        raise ValueError(
            "GEMINI_API_KEY is not set. Add it to .env, environment, or "
            ".streamlit/secrets.toml"
        )

    origin = origin.strip().upper()
    destination = destination.strip().upper()
    client = genai.Client(api_key=key)

    model_used = MODEL_ID
    search_notes = ""

    try:
        research_text, research_model = _research_route(
            client, origin, destination, depart_date, return_date
        )
        parsed, model_used = _structure_from_research(
            client,
            origin,
            destination,
            depart_date,
            return_date,
            loyalty_program,
            research_text,
            preferred_model=research_model,
        )
        search_notes = parsed.search_notes or (
            f"Schedules researched for {origin}-{destination} via verified timetables."
        )
    except Exception:
        parsed, model_used = _single_call_search(
            client, origin, destination, depart_date, return_date, loyalty_program
        )
        search_notes = parsed.search_notes or (
            f"Route-specific schedules for {origin}-{destination}."
        )

    rows = [f.model_dump() for f in parsed.flights]
    df = pd.DataFrame(rows)
    df = _validate_flights_df(df, origin, destination)

    if len(df) < 4:
        parsed, model_used = _single_call_search(
            client, origin, destination, depart_date, return_date, loyalty_program
        )
        rows = [f.model_dump() for f in parsed.flights]
        df = pd.DataFrame(rows)
        df = _validate_flights_df(df, origin, destination)
        search_notes = parsed.search_notes or search_notes

    if df.empty:
        raise RuntimeError(
            f"No verified flights found for {origin} → {destination}. "
            "Try a different date or verify on Google Flights."
        )

    required = {
        "flight_id",
        "carrier",
        "price",
        "duration_hours",
        "friction_index",
        "on_time_performance",
        "alliance_affinity",
    }
    missing = required - set(df.columns)
    if missing:
        raise RuntimeError(f"Gemini response missing columns: {missing}")

    df["on_time_performance"] = df["on_time_performance"].clip(0, 1)
    df["alliance_affinity"] = df["alliance_affinity"].astype(int).clip(0, 1)
    df.attrs["search_notes"] = search_notes
    df.attrs["model_used"] = model_used
    return df
