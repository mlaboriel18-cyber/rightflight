import base64
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from flight_matcher import (
    INTENT_OPTIONS,
    calculate_convenience_score,
    generate_weights,
)
from gemini_search import MODEL_ID, resolve_api_key, search_flights_with_gemini
from google_flights import build_google_flights_url

load_dotenv()

ASSETS_DIR = Path(__file__).parent / "assets"
NYC_SKYLINE = ASSETS_DIR / "nyc_skyline.jpg"


@st.cache_data
def _nyc_background_styles() -> str:
    encoded = base64.b64encode(NYC_SKYLINE.read_bytes()).decode()
    return f"""
    <style>
    .stApp {{
        background: linear-gradient(
            rgba(248, 250, 252, 0.82),
            rgba(248, 250, 252, 0.90)
        ),
        url("data:image/jpeg;base64,{encoded}") center center / cover no-repeat fixed;
    }}
    [data-testid="stAppViewContainer"] > .main {{
        background-color: rgba(255, 255, 255, 0.78);
        border-radius: 12px;
        padding: 1rem 2rem 2rem;
        margin: 0.5rem 1rem 1rem 0;
    }}
    section[data-testid="stSidebar"] {{
        background-color: rgba(255, 255, 255, 0.86);
        backdrop-filter: blur(4px);
    }}
    section[data-testid="stSidebar"] > div {{
        background-color: transparent;
    }}
    [data-testid="stHeader"] {{
        background-color: rgba(255, 255, 255, 0.6);
        backdrop-filter: blur(6px);
    }}
    </style>
    """


st.set_page_config(
    page_title="Flight Convenience Matcher",
    page_icon="✈️",
    layout="wide",
)

st.markdown(_nyc_background_styles(), unsafe_allow_html=True)

st.title("✈️ Flight Convenience Matcher")
st.caption(
    f"Live flight search powered by **{MODEL_ID}** · ranked by your convenience profile"
)

with st.sidebar:
    st.header("Trip details")
    origin = st.text_input("From (airport or city)", value="JFK", max_chars=3).upper()
    destination = st.text_input("To (airport or city)", value="LAX", max_chars=3).upper()
    depart_date = st.date_input("Depart", value=date.today() + timedelta(days=14))
    round_trip = st.checkbox("Round trip")
    return_date = None
    if round_trip:
        return_date = st.date_input(
            "Return",
            value=depart_date + timedelta(days=7),
            min_value=depart_date,
        )

    loyalty = st.text_input(
        "Frequent flyer / alliance (optional)",
        placeholder="e.g. Delta SkyMiles, Star Alliance",
    )

    st.divider()
    st.header("Traveler profile")
    intent_label = st.selectbox(
        "What matters most?",
        options=list(INTENT_OPTIONS.keys()),
    )
    intent = INTENT_OPTIONS[intent_label]

    st.divider()
    if origin and destination and origin != destination:
        google_flights_url = build_google_flights_url(
            origin, destination, depart_date, return_date
        )
        st.link_button(
            "Open on Google Flights",
            google_flights_url,
            use_container_width=True,
        )
        with st.expander("Google Flights URL"):
            st.code(google_flights_url, language=None)

    st.divider()
    if not resolve_api_key():
        st.warning("Set `GEMINI_API_KEY` in `.env` or `.streamlit/secrets.toml`")
    search = st.button("Find best flights", type="primary", use_container_width=True)

if search:
    if not origin or not destination:
        st.error("Enter both origin and destination.")
        st.stop()
    if origin == destination:
        st.error("Origin and destination must differ.")
        st.stop()
    if not resolve_api_key():
        st.error(
            "Gemini API key required. Copy `.env.example` to `.env` and add your key, "
            "or create `.streamlit/secrets.toml` from `.streamlit/secrets.toml.example`."
        )
        st.stop()

    route = f"{origin} → {destination}"
    dates = depart_date.strftime("%b %d, %Y")
    if return_date:
        dates += f" – {return_date.strftime('%b %d, %Y')}"

    with st.spinner(
        f"Searching flights with {MODEL_ID} (retries & fallbacks if busy)…"
    ):
        try:
            flights_df = search_flights_with_gemini(
                origin=origin,
                destination=destination,
                depart_date=depart_date,
                return_date=return_date,
                loyalty_program=loyalty.strip() or None,
            )
        except Exception as exc:
            st.error(f"Flight search failed: {exc}")
            st.stop()

    ranked = calculate_convenience_score(flights_df, intent=intent)
    weights = generate_weights(intent)

    google_flights_url = build_google_flights_url(
        origin, destination, depart_date, return_date
    )

    st.subheader(f"Best matches: {route}")
    st.markdown(f"**Dates:** {dates} · **Profile:** {intent_label}")

    st.link_button(
        "Verify live fares on Google Flights →",
        google_flights_url,
    )
    with st.expander("Google Flights URL (copy)"):
        st.code(google_flights_url, language=None)

    model_used = flights_df.attrs.get("model_used")
    if model_used and model_used != MODEL_ID:
        st.caption(f"Served by **{model_used}** ({MODEL_ID} was busy).")

    notes = flights_df.attrs.get("search_notes")
    if notes:
        st.caption(notes)

    top = ranked.iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Top pick", f"{top['carrier']} ({top['flight_id']})")
    c2.metric("Price", f"${top['price']:.0f}")
    c3.metric("Duration", f"{top['duration_hours']:.1f} h")
    c4.metric("Convenience score", f"{top['convenience_score']:.3f}")

    display_cols = [
        "flight_id",
        "carrier",
        "price",
        "duration_hours",
        "friction_index",
        "on_time_performance",
        "alliance_affinity",
        "convenience_score",
    ]
    optional = ["stops", "depart_time"]
    for col in optional:
        if col in ranked.columns:
            display_cols.insert(2, col)

    table = ranked[display_cols].copy()
    if "on_time_performance" in table.columns:
        table["on_time_performance"] = (table["on_time_performance"] * 100).map(
            "{:.0f}%".format
        )
    table["convenience_score"] = table["convenience_score"].map("{:.3f}".format)

    col_names = {
        "flight_id": "Flight",
        "carrier": "Carrier",
        "depart_time": "Departs",
        "stops": "Stops",
        "price": "Price ($)",
        "duration_hours": "Duration (h)",
        "friction_index": "Friction",
        "on_time_performance": "On-time %",
        "alliance_affinity": "Alliance match",
        "convenience_score": "Score",
    }
    table.columns = [col_names.get(c, c) for c in table.columns]

    st.dataframe(table, use_container_width=True, hide_index=True)

    with st.expander("How scoring weights apply for this profile"):
        wdf = pd.DataFrame(
            [
                {"Factor": k.replace("_", " ").title(), "Weight": f"{v:.0%}"}
                for k, v in weights.items()
            ]
        )
        st.dataframe(wdf, hide_index=True, use_container_width=True)

    with st.expander("Utility breakdown (normalized 0–1)"):
        util_cols = [
            "flight_id",
            "u_price",
            "u_duration",
            "u_friction",
            "u_reliability",
            "u_affinity",
        ]
        util = ranked[util_cols].copy()
        for col in util_cols[1:]:
            util[col] = util[col].map("{:.2f}".format)
        util.columns = [
            "Flight",
            "Price utility",
            "Duration utility",
            "Friction utility",
            "Reliability utility",
            "Affinity utility",
        ]
        st.dataframe(util, hide_index=True, use_container_width=True)

else:
    st.markdown(
        "Set your **route**, **dates**, and **traveler profile** in the sidebar, "
        "then click **Find best flights**."
    )
    st.markdown(
        f"""
        **How it works**
        1. **{MODEL_ID}** searches for realistic fares and schedules (Google Search grounding).
        2. Each option is scored on price, duration, friction, reliability, and alliance fit.
        3. Results are ranked by your selected traveler profile.

        **Profiles**
        - **Balanced** — even tradeoffs across price, time, and comfort
        - **Business — urgent** — fastest, most reliable, lowest friction
        - **Budget backpacker** — lowest fare first
        - **Family leisure** — smooth connections and low hassle
        """
    )
