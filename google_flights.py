"""Build Google Flights URLs from trip search parameters."""

from __future__ import annotations

from datetime import date
from typing import Optional
from urllib.parse import quote


def _format_leg_date(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def build_google_flights_query(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date] = None,
) -> str:
    """Natural-language query string used by Google Travel Flights."""
    origin = origin.strip().upper()
    destination = destination.strip().upper()
    depart = _format_leg_date(depart_date)

    if return_date:
        ret = _format_leg_date(return_date)
        return (
            f"Flights from {origin} to {destination} on {depart} through {ret}"
        )
    return f"Flights from {origin} to {destination} on {depart}"


def build_google_flights_url(
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date] = None,
) -> str:
    """Primary Google Flights URL (travel/flights search with encoded query)."""
    query = build_google_flights_query(
        origin, destination, depart_date, return_date
    )
    return f"https://www.google.com/travel/flights?q={quote(query)}"


def build_google_flights_flight_url(
    flight_id: str,
    origin: str,
    destination: str,
    depart_date: date,
    return_date: Optional[date] = None,
    carrier: Optional[str] = None,
) -> str:
    """Google Flights URL for the trip plus the specific flight number(s) in that row."""
    origin = origin.strip().upper()
    destination = destination.strip().upper()
    depart = _format_leg_date(depart_date)

    flight_nums = " ".join(
        part.replace("-", " ").strip()
        for part in flight_id.split(" · ")
        if part.strip()
    )

    if return_date:
        ret = _format_leg_date(return_date)
        query = f"Flights from {origin} to {destination} on {depart} through {ret}"
    else:
        query = f"Flights from {origin} to {destination} on {depart}"

    if carrier:
        query += f" {carrier.strip()}"
    if flight_nums:
        query += f" {flight_nums}"

    return f"https://www.google.com/travel/flights?q={quote(query)}"


if __name__ == "__main__":
    sample_depart = date(2026, 6, 15)
    sample_return = date(2026, 6, 22)

    print(build_google_flights_url("JFK", "LAX", sample_depart))
    print(build_google_flights_url("JFK", "LAX", sample_depart, sample_return))
    print(build_google_flights_flight_url("AA-177", "JFK", "LAX", sample_depart, sample_return))
