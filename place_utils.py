"""Place labels and region enrichment for airport/city search."""

from __future__ import annotations

from typing import Any, Optional

COUNTRY_NAMES: dict[str, str] = {
    "US": "United States",
    "CA": "Canada",
    "GB": "United Kingdom",
    "FR": "France",
    "DE": "Germany",
    "IT": "Italy",
    "ES": "Spain",
    "MX": "Mexico",
    "JP": "Japan",
    "AU": "Australia",
    "NL": "Netherlands",
    "CH": "Switzerland",
    "IE": "Ireland",
    "PT": "Portugal",
    "BR": "Brazil",
    "IN": "India",
    "CN": "China",
    "KR": "South Korea",
    "SG": "Singapore",
    "AE": "United Arab Emirates",
}

CITY_REGION: dict[str, str] = {
    "NYC": "NY",
    "CHI": "IL",
    "WAS": "DC",
    "DFW": "TX",
    "HOU": "TX",
    "DTT": "MI",
    "YTO": "ON",
    "YVR": "BC",
    "YMQ": "QC",
}

US_AIRPORT_STATE: dict[str, str] = {
    "ATL": "GA",
    "AUS": "TX",
    "BNA": "TN",
    "BOS": "MA",
    "BWI": "MD",
    "CLT": "NC",
    "CVG": "OH",
    "DAL": "TX",
    "DCA": "DC",
    "DEN": "CO",
    "DFW": "TX",
    "DTW": "MI",
    "EWR": "NJ",
    "FLL": "FL",
    "HNL": "HI",
    "IAD": "VA",
    "IAH": "TX",
    "IND": "IN",
    "JAX": "FL",
    "JFK": "NY",
    "LAS": "NV",
    "LAX": "CA",
    "LGA": "NY",
    "MCO": "FL",
    "MDW": "IL",
    "MIA": "FL",
    "MSP": "MN",
    "MSY": "LA",
    "OAK": "CA",
    "ORD": "IL",
    "PDX": "OR",
    "PHL": "PA",
    "PHX": "AZ",
    "PIT": "PA",
    "RDU": "NC",
    "SAN": "CA",
    "SAT": "TX",
    "SEA": "WA",
    "SFO": "CA",
    "SJC": "CA",
    "SLC": "UT",
    "SMF": "CA",
    "STL": "MO",
    "TPA": "FL",
}

SKIP_AIRPORTS = {"NYS", "XNY", "QQS"}

AIRPORT_PRIORITY: dict[str, int] = {
    "JFK": 1,
    "LGA": 2,
    "EWR": 3,
    "LAX": 1,
    "SFO": 2,
    "OAK": 3,
    "SJC": 4,
    "ORD": 1,
    "MDW": 2,
    "LHR": 1,
    "LGW": 2,
    "STN": 3,
    "LCY": 4,
}


def country_name(country_code: str) -> str:
    return COUNTRY_NAMES.get(country_code.upper(), country_code.upper())


def region_for_place(
    iata_code: str,
    city_name: Optional[str],
    country_code: str,
    *,
    place_type: str,
) -> Optional[str]:
    code = iata_code.upper()
    if country_code.upper() != "US":
        if country_code.upper() == "CA" and code in CITY_REGION:
            return CITY_REGION[code]
        return None
    if code in US_AIRPORT_STATE:
        return US_AIRPORT_STATE[code]
    if place_type == "city" and code in CITY_REGION:
        return CITY_REGION[code]
    if city_name:
        city_key = city_name.strip().lower()
        city_state = {
            "new york": "NY",
            "newark": "NJ",
            "los angeles": "CA",
            "san francisco": "CA",
            "chicago": "IL",
            "boston": "MA",
            "miami": "FL",
            "seattle": "WA",
            "washington": "DC",
            "atlanta": "GA",
            "dallas": "TX",
            "houston": "TX",
            "denver": "CO",
            "phoenix": "AZ",
            "las vegas": "NV",
            "orlando": "FL",
            "san diego": "CA",
        }
        return city_state.get(city_key)
    return None


def format_location_label(
    city_name: str,
    country_code: str,
    state: Optional[str] = None,
) -> str:
    country = country_name(country_code)
    if state:
        return f"{city_name}, {state}, {country}"
    return f"{city_name}, {country}"


def place_to_option(
    *,
    iata_code: str,
    place_type: str,
    city_name: str,
    country_code: str,
    airport_name: Optional[str] = None,
) -> dict[str, Any]:
    state = region_for_place(
        iata_code,
        city_name,
        country_code,
        place_type=place_type,
    )
    label = format_location_label(city_name, country_code, state)
    if place_type == "city":
        display = f"{label} · {iata_code} (all airports)"
    else:
        name = airport_name or iata_code
        display = f"{name} — {label} · {iata_code}"

    return {
        "iata_code": iata_code.upper(),
        "place_type": place_type,
        "airport_name": airport_name,
        "city_name": city_name,
        "state": state,
        "country": country_name(country_code),
        "country_code": country_code.upper(),
        "label": label,
        "display": display,
    }


def flatten_duffel_places(raw_places: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Turn Duffel suggestion payloads into selectable airport/city options."""
    options: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(option: dict[str, Any]) -> None:
        key = f"{option['place_type']}:{option['iata_code']}"
        if key in seen:
            return
        seen.add(key)
        options.append(option)

    for place in raw_places:
        place_type = str(place.get("type", "")).lower()
        country_code = str(place.get("iata_country_code", "")).upper()

        if place_type == "city":
            city_name = str(place.get("name") or place.get("city_name") or place.get("iata_code"))
            add(
                place_to_option(
                    iata_code=str(place["iata_code"]),
                    place_type="city",
                    city_name=city_name,
                    country_code=country_code,
                )
            )
            airports = place.get("airports") or []
            ranked = sorted(
                airports,
                key=lambda ap: AIRPORT_PRIORITY.get(str(ap.get("iata_code", "")), 50),
            )
            for airport in ranked:
                code = str(airport.get("iata_code", "")).upper()
                if not code or code in SKIP_AIRPORTS:
                    continue
                add(
                    place_to_option(
                        iata_code=code,
                        place_type="airport",
                        city_name=str(airport.get("city_name") or city_name),
                        country_code=str(airport.get("iata_country_code") or country_code),
                        airport_name=str(airport.get("name") or code),
                    )
                )
            continue

        if place_type == "airport":
            code = str(place.get("iata_code", "")).upper()
            if not code or code in SKIP_AIRPORTS:
                continue
            city_name = str(
                place.get("city_name")
                or (place.get("city") or {}).get("name")
                or code
            )
            add(
                place_to_option(
                    iata_code=code,
                    place_type="airport",
                    city_name=city_name,
                    country_code=country_code,
                    airport_name=str(place.get("name") or code),
                )
            )

    return options[:12]
