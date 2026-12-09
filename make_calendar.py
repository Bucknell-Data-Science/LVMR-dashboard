import pandas as pd
import holidays

YEAR = 2025

# Each day one line
cal = pd.DataFrame({"date": pd.date_range(f"{YEAR}-01-01", f"{YEAR}-12-31")})
# Label which day of the week
cal["weekday"] = cal["date"].dt.day_name()

us = holidays.US(years=YEAR)
# "AB" Alberta & "BC"
ca = holidays.CA(years=YEAR, subdiv="AB") + holidays.CA(years=YEAR, subdiv="BC")
cal["us_holiday"] = cal["date"].dt.date.map(us.get)
cal["ca_holiday"] = cal["date"].dt.date.map(ca.get)

# Las Vegas big events (dates from Laurie, Oct 2026)
def days(start, end):
    return pd.date_range(start, end)

lv_events = {
    "NASCAR (spring)": days("2025-03-14", "2025-03-16"),
    "Kenny Chesney at Sphere": pd.to_datetime([
        "2025-05-22", "2025-05-24", "2025-05-25", "2025-05-28", "2025-05-30",
        "2025-05-31", "2025-06-04", "2025-06-06", "2025-06-07", "2025-06-11",
        "2025-06-13", "2025-06-14", "2025-06-18", "2025-06-20", "2025-06-21"]),
    "Wizard of Oz debut at Sphere": days("2025-08-28", "2025-08-28"),
    "Eagles at Sphere": pd.to_datetime([
        "2025-10-03", "2025-10-04", "2025-10-10", "2025-10-11",
        "2025-10-31", "2025-11-01", "2025-11-07", "2025-11-08"]),
    "NASCAR (fall)": days("2025-10-10", "2025-10-12"),
    "F1 Las Vegas Grand Prix": days("2025-11-22", "2025-11-22"),
    "National Finals Rodeo": days("2025-12-04", "2025-12-13"),
}

# Events held at the resort itself
resort_events = {
    "Welcome Back Weekend": days("2025-10-17", "2025-10-18"),
    "LVM PBR Rodeo Weekend": days("2025-10-24", "2025-10-26"),
}

def event_column(events):
    rows = [(d, name) for name, dates in events.items() for d in dates]
    ev = pd.DataFrame(rows, columns=["date", "event"])
    return cal["date"].map(ev.groupby("date")["event"].agg("; ".join))

cal["lv_event"] = event_column(lv_events)
cal["resort_event"] = event_column(resort_events)

# TODO: Determine the holiday window column

cal.to_csv("calendar_2025.csv", index=False)
print(cal[cal["lv_event"].notna() | cal["resort_event"].notna()]
      [["date", "weekday", "lv_event", "resort_event"]].to_string(index=False))
print("LV event days:", cal["lv_event"].notna().sum(),
      "| Resort event days:", cal["resort_event"].notna().sum())