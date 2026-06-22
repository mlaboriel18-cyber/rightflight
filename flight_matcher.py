import numpy as np
import pandas as pd


def normalize_feature(series, calculation_type="minimize"):
    """Normalizes a feature column to a 0 to 1 scale.

    minimize: lower values get higher scores (e.g., price, duration, friction)
    maximize: higher values get higher scores (e.g., reliability, alliance
    affinity)
    """
    min_val = series.min()
    max_val = series.max()

    # Avoid division by zero if all values are identical
    if min_val == max_val:
        return pd.Series(1.0, index=series.index)

    if calculation_type == "minimize":
        return (max_val - series) / (max_val - min_val)
    elif calculation_type == "maximize":
        return (series - min_val) / (max_val - min_val)


def generate_weights(traveler_intent):
    """Dynamically yields scoring weights based on the inferred traveler profile.

    Weights must always sum to 1.0.
    """
    # Baseline default weights
    base_weights = {
        "price": 0.30,
        "duration": 0.25,
        "friction": 0.20,
        "reliability": 0.15,
        "affinity": 0.10,
    }

    if traveler_intent == "business_urgent":
        return {
            "price": 0.05,
            "duration": 0.40,
            "friction": 0.25,
            "reliability": 0.25,
            "affinity": 0.05,
        }
    elif traveler_intent == "budget_backpacker":
        return {
            "price": 0.65,
            "duration": 0.10,
            "friction": 0.10,
            "reliability": 0.05,
            "affinity": 0.10,
        }
    elif traveler_intent == "family_leisure":
        return {
            "price": 0.25,
            "duration": 0.20,
            "friction": 0.40,
            "reliability": 0.10,
            "affinity": 0.05,
        }

    return base_weights


def calculate_convenience_score(flight_df, intent="default"):
    """Scores and ranks itineraries based on dynamic multi-criteria utility."""
    df = flight_df.copy()

    # 1. Normalize features to a standardized 0-1 utility scale
    df["u_price"] = normalize_feature(df["price"], "minimize")
    df["u_duration"] = normalize_feature(df["duration_hours"], "minimize")
    df["u_friction"] = normalize_feature(df["friction_index"], "minimize")
    df["u_reliability"] = normalize_feature(
        df["on_time_performance"], "maximize"
    )
    df["u_affinity"] = normalize_feature(df["alliance_affinity"], "maximize")

    # 2. Extract weights matching the user's context
    w = generate_weights(intent)

    # 3. Calculate the aggregate weighted Convenience Score
    df["convenience_score"] = (
        (df["u_price"] * w["price"])
        + (df["u_duration"] * w["duration"])
        + (df["u_friction"] * w["friction"])
        + (df["u_reliability"] * w["reliability"])
        + (df["u_affinity"] * w["affinity"])
    )

    # 4. Sort with the most convenient flight option first
    return df.sort_values(by="convenience_score", ascending=False)


def get_sample_flights(origin: str, destination: str) -> pd.DataFrame:
    """Demo inventory for a route until a live flight API is wired in."""
    _ = (origin, destination)  # reserved for future search API
    raw_flight_data = {
        "flight_id": ["AA-101", "NK-99", "DL-452", "UA-881"],
        "carrier": ["American", "Spirit", "Delta", "United"],
        "price": [450, 180, 520, 410],
        "duration_hours": [6.5, 9.0, 6.0, 8.5],
        "friction_index": [1.0, 3.5, 0.0, 2.0],
        "on_time_performance": [0.82, 0.68, 0.89, 0.79],
        "alliance_affinity": [1, 0, 1, 0],
    }
    return pd.DataFrame(raw_flight_data)


INTENT_OPTIONS = {
    "Balanced (default)": "default",
    "Business — urgent": "business_urgent",
    "Budget backpacker": "budget_backpacker",
    "Family leisure": "family_leisure",
}


if __name__ == "__main__":
    flights_df = get_sample_flights("JFK", "LAX")

    print("=== SAMPLE INVENTORY ===")
    print(
        flights_df[["flight_id", "carrier", "price", "duration_hours"]].to_string(
            index=False
        )
    )

    print("\n=== TOP MATCH FOR BUSINESS URGENT TRAVELER ===")
    biz_results = calculate_convenience_score(flights_df, intent="business_urgent")
    print(
        biz_results[["flight_id", "carrier", "convenience_score"]]
        .head(2)
        .to_string(index=False)
    )

    print("\n=== TOP MATCH FOR BUDGET BACKPACKER ===")
    budget_results = calculate_convenience_score(
        flights_df, intent="budget_backpacker"
    )
    print(
        budget_results[["flight_id", "carrier", "convenience_score"]]
        .head(2)
        .to_string(index=False)
    )
