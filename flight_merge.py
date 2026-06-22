"""Merge verified schedule flight numbers with live Duffel fares."""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd

MIN_FARE_OPTIONS = 5
MAX_FARE_OPTIONS = 10


def _minutes_since_midnight(value: Any) -> Optional[int]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text == "—":
        return None
    parts = text.split(":")
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]) * 60 + int(parts[1])
    except ValueError:
        return None


def _time_distance_minutes(left: Any, right: Any) -> int:
    a = _minutes_since_midnight(left)
    b = _minutes_since_midnight(right)
    if a is None or b is None:
        return 9999
    diff = abs(a - b)
    return min(diff, 1440 - diff)


def _carrier_iata(row: pd.Series | dict[str, Any]) -> str:
    if isinstance(row, pd.Series):
        if "carrier_iata" in row.index and pd.notna(row["carrier_iata"]):
            return str(row["carrier_iata"]).upper()
        flight_id = str(row["flight_id"])
    else:
        if row.get("carrier_iata"):
            return str(row["carrier_iata"]).upper()
        flight_id = str(row["flight_id"])
    return flight_id.split(" · ")[0].split("-", 1)[0].upper()


def _match_score(
    schedule: pd.Series,
    offer: pd.Series,
    *,
    require_via: bool,
    ignore_time: bool = False,
) -> int:
    if _carrier_iata(schedule) != _carrier_iata(offer):
        return 9999

    sched_stops = int(schedule.get("stops", 0) or 0)
    offer_stops = int(offer.get("stops", 0) or 0)
    if sched_stops != offer_stops:
        return 9999

    if require_via and sched_stops > 0:
        sched_via = str(schedule.get("via") or "").upper()
        offer_via = str(offer.get("via") or "").upper()
        if sched_via and offer_via and sched_via != offer_via:
            return 9999

    if ignore_time:
        return 0

    return _time_distance_minutes(schedule.get("depart_time"), offer.get("depart_time"))


def _find_best_offer(
    schedule: pd.Series,
    offers: pd.DataFrame,
    used_indices: set[int],
    *,
    require_via: bool,
    max_minutes: int,
    ignore_time: bool = False,
) -> Optional[tuple[int, pd.Series]]:
    best_idx: Optional[int] = None
    best_offer: Optional[pd.Series] = None
    best_score = max_minutes + 1

    for idx, offer in offers.iterrows():
        if idx in used_indices:
            continue
        score = _match_score(
            schedule,
            offer,
            require_via=require_via,
            ignore_time=ignore_time,
        )
        if score > max_minutes:
            continue
        if ignore_time:
            if best_offer is None or float(offer["price"]) < float(best_offer["price"]):
                best_score = score
                best_idx = idx
                best_offer = offer
            continue
        if score < best_score:
            best_score = score
            best_idx = idx
            best_offer = offer

    if best_idx is None or best_offer is None:
        return None
    return best_idx, best_offer


def _pad_with_duffel_offers(merged: pd.DataFrame, offers: pd.DataFrame) -> pd.DataFrame:
    """Fill out the results list with additional live Duffel fares when needed."""
    if merged.empty:
        return offers.head(MAX_FARE_OPTIONS).reset_index(drop=True)

    if len(merged) >= MIN_FARE_OPTIONS:
        return merged.head(MAX_FARE_OPTIONS).reset_index(drop=True)

    existing_ids = set(merged["flight_id"].astype(str))
    extras: list[dict[str, Any]] = []

    for _, offer in offers.iterrows():
        flight_id = str(offer["flight_id"])
        if flight_id in existing_ids:
            continue
        extras.append(offer.to_dict())
        existing_ids.add(flight_id)
        if len(merged) + len(extras) >= MIN_FARE_OPTIONS:
            break

    if not extras:
        return merged.head(MAX_FARE_OPTIONS).reset_index(drop=True)

    padded = pd.concat([merged, pd.DataFrame(extras)], ignore_index=True)
    return padded.head(MAX_FARE_OPTIONS).reset_index(drop=True)


def merge_schedules_with_duffel_prices(
    schedule_df: pd.DataFrame,
    duffel_df: pd.DataFrame,
) -> pd.DataFrame:
    """Use Gemini-verified flight numbers with Duffel live prices."""
    if schedule_df.empty:
        return duffel_df
    if duffel_df.empty:
        return schedule_df

    offers = duffel_df.copy()
    used_indices: set[int] = set()
    merged_rows: list[dict[str, Any]] = []

    match_passes = (
        {"require_via": True, "max_minutes": 90, "ignore_time": False},
        {"require_via": False, "max_minutes": 180, "ignore_time": False},
        {"require_via": False, "max_minutes": 360, "ignore_time": False},
        {"require_via": False, "max_minutes": 0, "ignore_time": True},
    )

    for _, schedule in schedule_df.iterrows():
        matched: Optional[tuple[int, pd.Series]] = None
        for rules in match_passes:
            matched = _find_best_offer(
                schedule,
                offers,
                used_indices,
                require_via=rules["require_via"],
                max_minutes=rules["max_minutes"],
                ignore_time=rules["ignore_time"],
            )
            if matched:
                break

        if not matched:
            continue

        idx, offer = matched
        used_indices.add(idx)

        row = schedule.to_dict()
        row["price"] = float(offer["price"])
        row["duration_hours"] = float(offer.get("duration_hours", row.get("duration_hours", 0)))
        row["depart_time"] = offer.get("depart_time") or row.get("depart_time")
        row["friction_index"] = float(offer.get("friction_index", row.get("friction_index", 0)))
        row["on_time_performance"] = float(
            offer.get("on_time_performance", row.get("on_time_performance", 0.78))
        )
        row["alliance_affinity"] = int(
            offer.get("alliance_affinity", row.get("alliance_affinity", 0))
        )
        merged_rows.append(row)

    if not merged_rows:
        return offers.head(MAX_FARE_OPTIONS).reset_index(drop=True)

    merged = pd.DataFrame(merged_rows)
    merged = merged.drop_duplicates(subset=["flight_id"], keep="first")
    merged = _pad_with_duffel_offers(merged, offers)
    merged.attrs.update(schedule_df.attrs)
    merged.attrs["pricing_source"] = "duffel"
    merged.attrs["schedule_source"] = "verified"
    verified_count = len(merged_rows)
    if len(merged) > verified_count:
        merged.attrs["search_notes"] = (
            "Verified flight numbers where available, plus additional live fares "
            "for your route and dates."
        )
    else:
        merged.attrs["search_notes"] = (
            "Verified flight numbers matched to live fares for your route and dates."
        )
    return merged
