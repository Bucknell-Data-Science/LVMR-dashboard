import pandas as pd
import streamlit as st
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "motorcoachdata_new.csv"

RENTER = "renter"

COLD = {"WA", "OR", "ID", "MT", "WY", "ND", "SD", "MN", "WI", "MI", "IA", "NE",
        "CO", "UT", "AK", "NY", "PA", "NJ", "CT", "MA", "VT", "NH", "ME", "OH",
        "IL", "IN"}

def classify_origin(row):
    if row["guest_address_country"] == "CA":
        return "Canada"
    if row["guest_address_country"] == "US":
        return "Cold US" if row["guest_address_state"] in COLD else "Warm/Nearby US"
    return "Other"

@st.cache_data
def load_data():
    df = pd.read_csv(DATA_FILE, dtype={"guest_address_postal_code": "string"})
    for column in ["start_date", "end_date", "booked_at"]:
        df[column] = pd.to_datetime(df[column], format="%m/%d/%Y")
    df["origin_group"] = df.apply(classify_origin, axis=1)
    return df

@st.cache_data
def load_calendar():
    cal = pd.read_csv("calendar_2025.csv", parse_dates=["date"])
    return cal

@st.cache_data
def load_bookings(*, include_same_day=False):
    """Load overnight bookings, optionally including zero-night arrivals."""
    b = pd.read_csv(DATA_FILE, dtype="string").drop(columns="_nights", errors="ignore")

    # Supply empty optional columns so missing data does not break the pages.
    for column in ["booked_at", "booking_type", "property_area_groups",
                   "guest_address_country", "guest_address_state"]:
        if column not in b:
            b[column] = pd.Series(pd.NA, index=b.index, dtype="string")

    # Clean text and remove duplicate export rows before calculating anything.
    for column in b:
        b[column] = b[column].str.strip().replace("", pd.NA)
    b = b.drop_duplicates().copy()

    for column in ["start_date", "end_date", "booked_at"]:
        b[column] = pd.to_datetime(b[column], format="mixed", errors="coerce").dt.normalize()

    b["Stay nights"] = (b["end_date"] - b["start_date"]).dt.days
    minimum_nights = 0 if include_same_day else 1
    b = b.loc[b["property_code"].notna() & b["Stay nights"].ge(minimum_nights)].copy()
    b["Booking type"] = b["booking_type"].str.casefold().fillna("Unknown")
    return b.reset_index(drop=True)
