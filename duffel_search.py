"""Live flight search and pricing via the Duffel API."""

from __future__ import annotations

import os
import re
from datetime import date, datetime
from typing import Any, Optional

import httpx
import pandas as pd

from place_utils import US_AIRPORT_STATE

DUFFEL_API_BASE = "https://api.duffel.com"
DUFFEL_VERSION = "v2"
REQUEST_TIMEOUT_SEC = 90.0
US_DOMESTIC_CARRIERS = {
    "AA",
    "DL",
    "UA",
    "B6",
    "AS",
    "WN",
    "NK",
    "F9",
    "HA",
    "G4",
    "SY",
}

US_PLACE_CODES = set(US_AIRPORT_STATE) | {"NYC", "CHI", "WAS", "HOU", "DFW", "DTT", "PHX", "LAS", "MCO", "BOS", "SEA", "MIA", "ATL", "MSP", "PDX", "SAN", "SLC"}

MAX_RESULTS = 10
MIN_RESULTS = 5

# Rough on-time defaults when Duffel does not supply reliability data.
CARRIER_ON_TIME: dict[str, float] = {
    "AA": 0.82,
    "DL": 0.86,
    "UA": 0.79,
    "B6": 0.74,
    "AS": 0.84,
    "WN": 0.76,
    "NK": 0.68,
    "F9": 0.72,
    "BA": 0.80,
    "IB": 0.78,
}

ALLIANCE_CARRIERS: dict[str, set[str]] = {
    "oneworld": {"AA", "BA", "IB", "AS", "QF", "CX", "JL"},
    "skyteam": {"DL", "AF", "KL", "AM", "KE", "VS"},
    "star": {"UA", "LH", "AC", "NH", "SQ", "TK", "LX"},
}

LOYALTY_HINTS: dict[str, str] = {
    "aa": "oneworld",
    "american": "oneworld",
    "aadvantage": "oneworld",
    "alaska": "oneworld",
    "mileage plan": "oneworld",
    "delta": "skyteam",
    "skymiles": "skyteam",
    "united": "star",
    "mileageplus": "star",
    "aeroplan": "star",
    "lufthansa": "star",
    "flying blue": "skyteam",
}


def resolve_duffel_key(explicit: Optional[str] = None) -> str:
    if explicit:
        return explicit.strip()
    return os.environ.get("DUFFEL_API_KEY", "").strip()


def _parse_iso_duration(iso_duration: Optional[str]) -> float:
    if not iso_duration:
        return 0.0
    match = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso_duration)
    if not match:
        return 0.0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours + minutes / 60 + seconds / 3600


def _format_depart_time(iso_timestamp: Optional[str]) -> str:
    if not iso_timestamp:
        return "—"
    try:
        dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        return dt.strftime("%H:%M")
    except ValueError:
        return "—"


def _format_flight_number(number: str) -> str:
    raw = str(number).strip().upper()
    if raw.isdigit():
        return str(int(raw))
    return raw


def _segment_flight_id(segment: dict[str, Any]) -> str:
    marketing = segment.get("marketing_carrier") or {}
    carrier = str(marketing.get("iata_code") or "XX").upper()
    number = segment.get("marketing_carrier_flight_number") or segment.get(
        "operating_carrier_flight_number", ""
    )
    return f"{carrier}-{_format_flight_number(number)}"


def _segment_carrier_name(segment: dict[str, Any]) -> tuple[str, str]:
    marketing = segment.get("marketing_carrier") or {}
    operating = segment.get("operating_carrier") or {}
    carrier = marketing if marketing.get("iata_code") else operating
    iata = str(carrier.get("iata_code", "XX")).upper()
    name = str(carrier.get("name") or iata)
    return iata, name


def _place_code(place: dict[str, Any]) -> str:
    return str(place.get("iata_code") or "").upper()


def _place_city_code(place: dict[str, Any]) -> str:
    city = place.get("city") or {}
    return str(
        place.get("iata_city_code") or city.get("iata_code") or ""
    ).upper()


def _matches_search_place(place: dict[str, Any], search_code: str) -> bool:
    search_code = search_code.upper()
    if _place_code(place) == search_code:
        return True
    return _place_city_code(place) == search_code


def _offer_matches_route(
    offer: dict[str, Any],
    origin: str,
    destination: str,
) -> bool:
    outbound = offer.get("slices") or []
    if not outbound:
        return False

    segments = outbound[0].get("segments") or []
    if not segments:
        return False

    for idx in range(len(segments) - 1):
        current_dest = _place_code(segments[idx].get("destination") or {})
        next_origin = _place_code(segments[idx + 1].get("origin") or {})
        if current_dest != next_origin:
            return False

    first_origin = segments[0].get("origin") or {}
    last_destination = segments[-1].get("destination") or {}
    if not _matches_search_place(first_origin, origin):
        return False
    if not _matches_search_place(last_destination, destination):
        return False
    return True


def _connection_hub(segments: list[dict[str, Any]]) -> Optional[str]:
    if len(segments) < 2:
        return None
    return (segments[0].get("destination") or {}).get("iata_code")


def _layover_hours(prev_segment: dict[str, Any], next_segment: dict[str, Any]) -> float:
    try:
        arrive = datetime.fromisoformat(
            str(prev_segment["arriving_at"]).replace("Z", "+00:00")
        )
        depart = datetime.fromisoformat(
            str(next_segment["departing_at"]).replace("Z", "+00:00")
        )
        return max(0.0, (depart - arrive).total_seconds() / 3600)
    except (KeyError, ValueError, TypeError):
        return 2.0


def _friction_index(segments: list[dict[str, Any]]) -> float:
    stops = max(0, len(segments) - 1)
    if stops == 0:
        return 0.0

    friction = float(stops)
    for i in range(stops):
        layover = _layover_hours(segments[i], segments[i + 1])
        if layover > 4:
            friction += 1.5
        elif layover > 2:
            friction += 0.75
    return round(friction, 1)


def _carrier_on_time(iata_code: str) -> float:
    return CARRIER_ON_TIME.get(iata_code.upper(), 0.78)


def _alliance_for_loyalty(loyalty_program: Optional[str]) -> Optional[str]:
    if not loyalty_program:
        return None
    lower = loyalty_program.lower()
    for hint, alliance in LOYALTY_HINTS.items():
        if hint in lower:
            return alliance
    return None


def _alliance_affinity(
    carrier_iata: str,
    loyalty_program: Optional[str],
) -> int:
    alliance = _alliance_for_loyalty(loyalty_program)
    if not alliance:
        return 0
    return 1 if carrier_iata.upper() in ALLIANCE_CARRIERS.get(alliance, set()) else 0


def _offer_to_row(
    offer: dict[str, Any],
    origin: str,
    destination: str,
    loyalty_program: Optional[str],
) -> dict[str, Any]:
    outbound = offer["slices"][0]
    segments = outbound["segments"]
    segment_ids = [_segment_flight_id(seg) for seg in segments]
    primary = segments[0]
    carrier_iata, carrier_name = _segment_carrier_name(primary)

    currency = str(offer.get("total_currency", "USD")).upper()
    price = float(offer["total_amount"])
    if currency != "USD":
        raise ValueError(f"Unsupported currency {currency}")

    row: dict[str, Any] = {
        "flight_id": " · ".join(segment_ids),
        "carrier": carrier_name,
        "carrier_iata": carrier_iata,
        "origin": origin,
        "destination": destination,
        "price": price,
        "duration_hours": round(_parse_iso_duration(outbound.get("duration")), 2),
        "friction_index": _friction_index(segments),
        "on_time_performance": _carrier_on_time(carrier_iata),
        "alliance_affinity": _alliance_affinity(carrier_iata, loyalty_program),
        "stops": max(0, len(segments) - 1),
        "depart_time": _format_depart_time(primary.get("departing_at")),
        "duffel_offer_id": offer.get("id"),
    }

    if len(segment_ids) > 1:
        row["segment_flight_ids"] = segment_ids
        via = _connection_hub(segments)
        if via:
            row["via"] = via

    return row


def _prefer_domestic_carriers(
    rows: list[dict[str, Any]],
    origin: str,
    destination: str,
) -> list[dict[str, Any]]:
    """Drop foreign-carrier test inventory on US domestic routes when US options exist."""
    us_airports = US_PLACE_CODES
    if origin not in us_airports or destination not in us_airports:
        return rows

    domestic = [
        row
        for row in rows
        if str(row.get("carrier_iata", "")).upper() in US_DOMESTIC_CARRIERS
        or all(
            seg.split("-", 1)[0] in US_DOMESTIC_CARRIERS
            for seg in str(row.get("flight_id", "")).split(" · ")
            if "-" in seg
        )
    ]
    return domestic if len(domestic) >= 4 else rows


def _select_diverse_rows(rows: list[dict[str, Any]], limit: int = MAX_RESULTS) -> list[dict[str, Any]]:
    if len(rows) <= limit:
        return rows

    by_stops: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        by_stops.setdefault(int(row["stops"]), []).append(row)

    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def add(row: dict[str, Any]) -> None:
        fid = str(row["flight_id"])
        if fid in seen_ids:
            return
        seen_ids.add(fid)
        selected.append(row)

    for stop_count in sorted(by_stops):
        for row in by_stops[stop_count][:2]:
            add(row)
            if len(selected) >= limit:
                return selected[:limit]

    for row in rows:
        add(row)
        if len(selected) >= limit:
            break

    return selected[:limit]


def _dedupe_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    best: dict[str, dict[str, Any]] = {}
    for row in rows:
        fid = str(row["flight_id"])
        if fid not in best or float(row["price"]) < float(best[fid]["price"]):
            best[fid] = row
    return sorted(best.values(), key=lambda r: float(r["price"]))


def search_flights_with_duffel(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date] = None,
    loyalty_program: Optional[str] = None,
    api_key: Optional[str] = None,
) -> pd.DataFrame:
    """Search Duffel for live offers and return a scored-ready DataFrame."""
    key = resolve_duffel_key(api_key)
    if not key:
        raise ValueError(
            "DUFFEL_API_KEY is not set. Add it to .env or your environment."
        )

    origin = origin.strip().upper()
    destination = destination.strip().upper()

    slices: list[dict[str, str]] = [
        {
            "origin": origin,
            "destination": destination,
            "departure_date": depart_date.isoformat(),
        }
    ]
    if return_date:
        slices.append(
            {
                "origin": destination,
                "destination": origin,
                "departure_date": return_date.isoformat(),
            }
        )

    payload = {
        "data": {
            "slices": slices,
            "passengers": [{"type": "adult"}],
            "cabin_class": "economy",
        }
    }
    headers = {
        "Authorization": f"Bearer {key}",
        "Duffel-Version": DUFFEL_VERSION,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=REQUEST_TIMEOUT_SEC) as client:
        response = client.post(
            f"{DUFFEL_API_BASE}/air/offer_requests?return_offers=true",
            headers=headers,
            json=payload,
        )

    if response.status_code >= 400:
        detail = response.text[:500]
        raise RuntimeError(f"Duffel search failed ({response.status_code}): {detail}")

    offers = response.json().get("data", {}).get("offers") or []
    offers = [
        offer
        for offer in offers
        if _offer_matches_route(offer, origin, destination)
    ]
    if not offers:
        raise RuntimeError(
            f"No Duffel offers found for {origin} → {destination} on {depart_date.isoformat()}."
        )

    rows = [
        _offer_to_row(offer, origin, destination, loyalty_program) for offer in offers
    ]
    rows = [
        row
        for row in rows
        if not str(row["carrier"]).lower().startswith("duffel airways")
    ]
    rows = _dedupe_rows(rows)
    rows = _prefer_domestic_carriers(rows, origin, destination)
    pool = list(rows)
    rows = _select_diverse_rows(rows, limit=MAX_RESULTS)

    if len(rows) < MIN_RESULTS:
        seen = {str(r["flight_id"]) for r in rows}
        for row in sorted(pool, key=lambda r: float(r["price"])):
            flight_id = str(row["flight_id"])
            if flight_id in seen:
                continue
            rows.append(row)
            seen.add(flight_id)
            if len(rows) >= MIN_RESULTS:
                break

    if len(rows) < 1:
        raise RuntimeError("Duffel returned offers but none could be parsed.")

    df = pd.DataFrame(rows)
    df["on_time_performance"] = df["on_time_performance"].clip(0, 1)
    df["alliance_affinity"] = df["alliance_affinity"].astype(int).clip(0, 1)

    trip = f"{origin} → {destination}"
    if return_date:
        trip += f", return {return_date.isoformat()}"
    mode = "test" if key.startswith("duffel_test_") else "live"
    df.attrs["search_notes"] = (
        f"Live fares for {trip} from airline partners"
        + (" (Duffel test mode — sample inventory)." if mode == "test" else ".")
    )
    df.attrs["pricing_source"] = "duffel"

    return df


def suggest_places(query: str, api_key: Optional[str] = None) -> list[dict[str, Any]]:
    """Return airport/city suggestions for autocomplete."""
    from place_utils import flatten_duffel_places

    key = resolve_duffel_key(api_key)
    if not key:
        raise ValueError("DUFFEL_API_KEY is not set.")

    cleaned = query.strip()
    if len(cleaned) < 2:
        return []

    headers = {
        "Authorization": f"Bearer {key}",
        "Duffel-Version": DUFFEL_VERSION,
        "Accept": "application/json",
    }

    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            f"{DUFFEL_API_BASE}/places/suggestions",
            params={"query": cleaned},
            headers=headers,
        )

    if response.status_code >= 400:
        raise RuntimeError(f"Place search failed ({response.status_code}).")

    raw = response.json().get("data") or []
    return flatten_duffel_places(raw)
