"""Motorcoach resort booking analytics -- one consistent analysis pipeline.

Install: pip install pandas plotly country_converter
Run this file with data/bookings.csv next to your project. It displays each
chart in PyCharm's Plots tool window and exports the aggregate CSV tables.
In PyCharm, open Settings, search for "Python Plots", enable "Show plots in
tool window", and set "Max plots count" to at least 50. Run the file using
PyCharm's Run button, with the same interpreter that has the packages above.
Display requires PyCharm's Plotly backend. If it is unavailable,
the script gives setup instructions instead of opening an external browser.
Set SHOW_CHARTS = False if you only want the CSV tables.

Streamlit: import build_dashboard_charts and filter_tier_arrivals from
this module saved as booking_analytics.py. Importing does not run main().
build_dashboard_charts prepares only 1d, 3a, D, and G1 without network
requests or exports. Chart 3a combines Rental and Guest labels into
Guests / renters and keeps Owners and Other / unknown separate.

Definitions used throughout:
* An arrival is one retained booking/lot-stay ROW, not a count of people.
* Stay nights = local checkout date minus local check-in date; checkout excluded.
* Occupied lot-nights count each (property_code, date) once, even if rows overlap.
* Occupancy is BOOKED utilization of the full physical inventory, not verified
  completed occupancy or utilization of only the lots offered for rent.
* All charts share the same window and booking filters. Arrival-based charts
  use arrivals in that window and their full stay lengths; occupancy-based
  charts use only occupied nights inside that window.
"""

# Built-in Python helpers required for labels, distances, files, and diesel data.
from html import escape
from math import asin, cos, isfinite, radians, sin, sqrt
from pathlib import Path
from urllib.request import Request, urlopen
import logging
import re

# The only third-party packages used by this script.
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots
import country_converter as coco

logging.getLogger("country_converter").setLevel(logging.CRITICAL)

# ------------------------------ SETTINGS ---------------------------------
DATA_PATH = "data/bookings.csv"
OUTPUT_DIR = "booking_analytics_output"
EXTRA_START = None                 # Applies to EVERY chart; e.g. "2025-01-01"
EXTRA_END = "2026-01-01"           # Exclusive: ALL charts/statistics end December 31, 2025
AS_OF_DATE = None                  # Export date if known; otherwise today's date
EXTRA_RENTAL_BOOKING_TYPES = None   # None includes all types in EVERY chart
STATUS_COLUMN = None               # Set with INCLUDED_STATUSES to filter statuses
INCLUDED_STATUSES = None           # e.g. ["Confirmed", "Completed"] if verified
GUEST_ID_COLUMN = None             # Only a verified guest ID, never assume admin_email
LOT_CATEGORIES = None              # Optional {"LOT001": "Bronze", ...}; overrides CSV
TOP_ORIGINS = 10
MIN_ORIGIN_BOOKINGS = 5
TOP_TIER_ORIGINS = 5              # 1-5 named origins; other/unknown groups stay separate
SHOW_CHARTS = True                 # Display individual charts in PyCharm's Plots window

LOT_INVENTORY = {"Bronze": 35, "Silver": 48, "Gold": 50, "Diamond": 25}
TOTAL_LOTS = sum(LOT_INVENTORY.values())  # 158; includes lots with zero bookings
# Display scale for resort-wide occupancy only; the denominator stays 158 lots.
RESORT_OCCUPANCY_DISPLAY_MAX = 50
# Graphs 3a and 3d use explicit booking-type labels, never lot IDs, to identify owners.
# Matching ignores case and treats underscores/hyphens as spaces. Add verified
# export labels here; unrecognized labels remain "Other / unknown".
BOOKING_OCCUPANT_MAP = {
    "owner": "Owner", "owners": "Owner", "owner stay": "Owner",
    "owner use": "Owner", "owner booking": "Owner", "owner reservation": "Owner",
    "rent": "Rental", "rental": "Rental", "rentals": "Rental",
    "renter": "Rental", "renters": "Rental", "rental stay": "Rental",
    "rental stays": "Rental", "rental booking": "Rental", "rental bookings": "Rental",
    "rental reservation": "Rental", "rental reservations": "Rental",
    "guest": "Guest", "guests": "Guest", "guest stay": "Guest",
    "guest booking": "Guest", "guest reservation": "Guest",
}
OCCUPANT_GROUPS = ["Rental", "Guest", "Owner", "Other / unknown", "Overlapping types"]
# Okabe-Ito colors plus redundant shapes/patterns: https://jfly.uni-koeln.de/color/
# Tier colors identify categories; they do not attempt to imitate metal colors.
COLOR_SEQUENCE = ["#0072B2", "#E69F00", "#009E73", "#CC79A7",
                  "#D55E00", "#56B4E9", "#222222"]
TEXT_COLOR = "#222222"
UNKNOWN_COLOR = "#666666"
CATEGORY_COLORS = dict(zip(LOT_INVENTORY, COLOR_SEQUENCE[:4]))
CATEGORY_COLORS["Unknown"] = UNKNOWN_COLOR
LINE_DASHES = ["solid", "dash", "dot", "dashdot", "longdash", "longdashdot"]
MARKER_SYMBOLS = ["circle", "square", "diamond", "triangle-up", "cross", "triangle-down"]
BAR_PATTERNS = ["", "/", ".", "x", "-", "+", "|"]
# J1/J2 compare booking channels, using booking_source rather than booking_type.
# Exact aliases ignore case, spaces, underscores, and hyphens. Add only verified
# channel labels from your export. "Online" alone does not identify app use.
BOOKING_CHANNEL_ALIASES = {
    "app": "App", "mobile app": "App", "ios app": "App", "android app": "App",
    "iphone app": "App", "resort app": "App", "lvm app": "App", "lvm resort app": "App",
    "website": "Website", "web": "Website", "direct website": "Website",
    "resort website": "Website", "lvm website": "Website",
    "phone": "Phone", "telephone": "Phone", "phone call": "Phone", "call center": "Phone",
    "in person": "In person", "walk in": "In person", "front desk": "In person",
    "online": "Online (unspecified)", "internet": "Online (unspecified)",
}
BOOKING_CHANNEL_ORDER = ["App", "Website", "Phone", "In person", "Online (unspecified)",
                         "Other sources", "Unknown"]
BOOKING_CHANNEL_COLORS = dict(zip(BOOKING_CHANNEL_ORDER, COLOR_SEQUENCE))
BOOKING_CHANNEL_COLORS["Unknown"] = UNKNOWN_COLOR
BOOKING_CHANNEL_PATTERNS = dict(zip(BOOKING_CHANNEL_ORDER, BAR_PATTERNS))
# Cividis is designed for color-vision deficiency; reversing it makes high values dark.
CONTINUOUS_SCALE = "Cividis_r"
DEMAND_COLORS = dict(zip(["Lower", "Middle", "Higher"],
    px.colors.sample_colorscale(CONTINUOUS_SCALE, [0.15, 0.5, 0.9])))
DEMAND_COLORS.update({"Historical": COLOR_SEQUENCE[0], "Partial / on books": "#AAAAAA"})

# U.S. national monthly diesel benchmark (not a Las Vegas pump-price series).
# Optional offline CSV: month,diesel_usd_per_gallon; one row per month.
DIESEL_CSV_PATH = None
FETCH_DIESEL_ONLINE = True
# I3/J2: international origins and distant U.S. origins; adjust this cutoff as needed.
# Distance is straight-line from a representative state point, NOT road mileage
# or distance from the guest's address. Both graphs share this definition.
DISTANT_MIN_MILES = 1000
LAS_VEGAS_LAT_LON = (36.17, -115.14)  # Approximate Las Vegas city reference point.
DIESEL_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GASDESM"
# EIA source: https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMD_EPD2D_PTE_NUS_DPG&f=M
# Verified EIA release 2026-09-29. Used ONLY if the online download fails.
# September 2026 is a current-month observation, not a future estimate.
DIESEL_SNAPSHOT_RELEASE = "2026-09-29"
DIESEL_SNAPSHOT = {
    "2025-01": 3.634, "2025-02": 3.675, "2025-03": 3.585,
    "2025-04": 3.567, "2025-05": 3.499, "2025-06": 3.599,
    "2025-07": 3.779, "2025-08": 3.744, "2025-09": 3.748,
    "2025-10": 3.679, "2025-11": 3.822, "2025-12": 3.615,
    "2026-01": 3.523, "2026-02": 3.722, "2026-03": 4.921,
    "2026-04": 5.501, "2026-05": 5.600, "2026-06": 5.024,
    "2026-07": 4.955, "2026-08": 5.462, "2026-09": 6.291,
}

US_STATE_ABBR = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
    'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ',
    'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT',
    'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY',
    'District of Columbia': 'DC',
}


# Census representative internal points: state-level distance proxies, not addresses.
# 2025 states/DC/PR source (embedded so no geocoding/network is needed):
STATE_POINT_SOURCE = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_state_national.zip"
# AS/GU/MP/VI: Census ACS24 state table internal points:
TERRITORY_POINT_SOURCE = "https://tigerweb.geo.census.gov/tigerwebmain/Files/acs25/tigerweb_acs25_state_2024_acs24_us.html"
US_STATE_POINTS = {
    "AK": (63.347356, -152.839733),
    "AL": (32.739579, -86.843447),
    "AR": (34.895526, -92.444626),
    "AS": (-14.2668475, -170.6671854),
    "AZ": (34.203936, -111.606345),
    "CA": (37.155177, -119.543418),
    "CO": (38.993767, -105.508712),
    "CT": (41.579864, -72.746657),
    "DC": (38.904243, -77.016524),
    "DE": (38.998566, -75.441644),
    "FL": (28.398978, -82.5143),
    "GA": (32.629579, -83.423511),
    "GU": (13.4382885, 144.7729494),
    "HI": (19.828167, -155.495042),
    "IA": (42.070023, -93.493349),
    "ID": (44.348422, -114.558854),
    "IL": (40.102875, -89.152611),
    "IN": (39.901314, -86.291913),
    "KS": (38.498546, -98.38343),
    "KY": (37.533684, -85.29298),
    "LA": (30.708319, -91.604621),
    "MA": (42.15652, -71.489592),
    "MD": (38.946658, -76.674494),
    "ME": (45.409284, -68.666616),
    "MI": (44.844177, -85.660491),
    "MN": (46.315957, -94.199604),
    "MO": (38.350751, -92.456782),
    "MP": (15.0010865, 145.6181702),
    "MS": (32.686471, -89.656138),
    "MT": (47.051177, -109.634817),
    "NC": (35.53971, -79.130864),
    "ND": (47.442174, -100.460826),
    "NE": (41.543305, -99.811864),
    "NH": (43.672794, -71.584189),
    "NJ": (40.107274, -74.665201),
    "NM": (34.434684, -106.131618),
    "NV": (39.331093, -116.615147),
    "NY": (42.913397, -75.596272),
    "OH": (40.41493, -82.711997),
    "OK": (35.590081, -97.486779),
    "OR": (43.971712, -120.622958),
    "PA": (40.904604, -77.827523),
    "PR": (18.217648, -66.410799),
    "RI": (41.596485, -71.52649),
    "SC": (33.874178, -80.854264),
    "SD": (44.446796, -100.238176),
    "TN": (35.85846, -86.349634),
    "TX": (31.434703, -99.281824),
    "UT": (39.334993, -111.656333),
    "VA": (37.522251, -78.668194),
    "VI": (18.3392359, -64.9500433),
    "VT": (44.058954, -72.671017),
    "WA": (47.407324, -120.5758),
    "WI": (44.630907, -89.709392),
    "WV": (38.647285, -80.618327),
    "WY": (42.989659, -107.544392),
}
US_TERRITORY_CODES = {"PRI": "PR", "VIR": "VI", "GUM": "GU", "ASM": "AS", "MNP": "MP"}


def _clean(series):
    return series.astype("string").str.strip().replace("", pd.NA)


def _dates(series):
    parsed = series.map(lambda value: pd.to_datetime(value, errors="coerce"))
    try:
        dates = pd.to_datetime(parsed)
        if dates.dt.tz is not None:
            raise ValueError("Timezone-aware dates supplied.")
        return dates.dt.normalize()
    except (ValueError, AttributeError) as exc:
        raise ValueError("Use consistent timezone-naive resort-local dates.") from exc


def _category(value):
    if pd.isna(value):
        return None
    matches = set(re.findall(r"\b(bronze|silver|gold|diamond)\b", str(value).casefold()))
    return next(iter(matches)).title() if len(matches) == 1 else None


def _inventory_diagnostics(bookings, known_lots, categories, overrides):
    """Compare distinct lot IDs with capacity without reclassifying any records."""
    check = pd.DataFrame(index=pd.Index(LOT_INVENTORY, name="Category"))
    check["Supplied lots"] = pd.Series(LOT_INVENTORY)
    check["Identified lot IDs"] = [sum(categories.get(lot) == category for lot in known_lots)
                                   for category in check.index]
    check["Excess lot IDs"] = (check["Identified lot IDs"] - check["Supplied lots"]).clip(lower=0)
    check["Status"] = "Fewer IDs identified than supplied lots"
    check.loc[check["Identified lot IDs"].eq(check["Supplied lots"]), "Status"] = "Count matches; labels still require verification"
    check.loc[check["Excess lot IDs"].gt(0), "Status"] = "Inventory mismatch - review source labels / IDs"

    detail = pd.DataFrame(index=pd.Index(known_lots, name="property_code"))
    detail["Assigned category"] = [categories.get(lot, "Unknown") for lot in known_lots]
    detail["Mapping source"] = ["LOT_CATEGORIES override" if lot in overrides else "CSV category labels"
                                for lot in known_lots]
    detail["Supplied tier lots"] = detail["Assigned category"].map(LOT_INVENTORY)
    detail["Identified IDs in tier"] = detail["Assigned category"].map(check["Identified lot IDs"])
    detail["Tier inventory mismatch"] = detail["Assigned category"].map(check["Excess lot IDs"].gt(0)).eq(True)
    grouped = bookings.groupby("property_code")
    detail["Included source rows"] = grouped.size().reindex(known_lots, fill_value=0)
    detail["First check-in in source"] = grouped["start_date"].min().reindex(known_lots)
    detail["Last checkout in source"] = grouped["end_date"].max().reindex(known_lots)
    for source, output in [("property_area_groups", "Source category labels"),
                           ("booking_type", "Source booking types")]:
        if source in bookings:
            detail[output] = grouped[source].agg(
                lambda values: " | ".join(sorted({str(v) for v in values.dropna()}))
            ).reindex(known_lots).fillna("")
    return check, detail


def _heatmap(matrix, title, color_title, percent=False, customdata=None, hover=None):
    fig = go.Figure(go.Heatmap(
        x=matrix.columns.astype(str).tolist(), y=matrix.index.astype(str).tolist(),
        z=matrix.to_numpy(dtype=float), colorscale=CONTINUOUS_SCALE, zmin=0,
        zmax=100 if percent else None, hoverongaps=False,
        colorbar={"title": {"text": color_title}}, customdata=customdata,
        hovertemplate=hover or "%{y}<br>%{x}<br>Value: %{z:.1f}<extra></extra>",
    ))
    fig.update_layout(title=title, height=max(460, 23 * len(matrix) + 180))
    fig.update_yaxes(autorange="reversed", type="category", automargin=True)
    fig.update_xaxes(type="category", tickangle=-45)
    return fig


def _origin_trend_figures(origin_counts, medians, *, default_view="pattern", include_heatmap=True):
    """Compare seasonal timing and volume without changing the arrival counts."""
    totals = origin_counts.sum(axis=1)
    share = origin_counts.div(totals, axis=0) * 100
    other = "Other / unknown"
    # Rank the line-chart legend by volume, keeping the mixed group last.
    ranked = totals.sort_values(ascending=False, kind="stable").index.tolist()
    order = [origin for origin in ranked if origin != other]
    if other in ranked:
        order.append(other)
    if default_view not in {"pattern", "volume"}:
        raise ValueError("default_view must be pattern or volume.")
    show_volume = default_view == "volume"
    months = origin_counts.columns.tolist()
    year_label = _year_label(months)
    month_labels = pd.to_datetime(months).strftime("%b %Y").tolist()
    labels = {origin: f"{origin} (n={int(totals[origin]):,})"
              for origin in order}
    colors, symbols, dashes = COLOR_SEQUENCE, MARKER_SYMBOLS, LINE_DASHES
    hover = ("<b>%{fullData.name}</b><br>%{x}"
             "<br>Share of this origin's window arrivals: %{customdata[0]:.1f}%"
             "<br>Bookings arriving: %{customdata[1]:,.0f}"
             "<br>Median stay: %{customdata[2]}<extra></extra>")
    trend = go.Figure()
    for i, origin in enumerate(order):
        custom = [[float(share.loc[origin, month]), int(origin_counts.loc[origin, month]),
                   (f"{medians.loc[origin, month]:.1f} nights"
                    if pd.notna(medians.loc[origin, month]) else "No arrivals")]
                  for month in months]
        trend.add_trace(go.Scatter(
            x=month_labels, y=(origin_counts if show_volume else share).loc[origin].tolist(), name=labels[origin],
            mode="lines+markers", connectgaps=False,
            line={"color": UNKNOWN_COLOR if origin == other else colors[i % len(colors)],
                  "width": 3, "dash": dashes[i % len(dashes)]},
            marker={"size": 7, "symbol": symbols[i % len(symbols)]},
            # Start with six markets; every remaining series is in the legend.
            visible=True if (origin != other and i < 6) or len(order) == 1 else "legendonly",
            customdata=custom, hovertemplate=hover,
        ))

    pattern_title = (f"G1. When guests from each origin arrive — {year_label}"
                     "<br><sup>Monthly share of each origin's arrivals across the selected window</sup>")
    volume_title = (f"G1. Monthly arrivals by origin — {year_label}"
                    "<br><sup>Booking counts show the size of each geographic market</sup>")
    trend.update_layout(
        title={"text": volume_title if show_volume else pattern_title, "x": 0.02, "y": 0.94,
               "yanchor": "top", "font": {"size": 21}},
        height=720, hovermode="x unified", meta={"origin_view": default_view},
        legend={"title": {"text": "Origin | window total"}, "x": 1.02, "y": 1,
                "xanchor": "left", "font": {"size": 12},
                "itemclick": "toggle", "itemdoubleclick": "toggleothers"},
        updatemenus=[{
            "type": "buttons", "direction": "right", "x": 0, "y": 1.13,
            "xanchor": "left", "yanchor": "top", "showactive": True,
            "active": 1 if show_volume else 0,
            "buttons": [
                {"label": "Seasonal pattern (%)", "method": "update", "args": [
                    {"y": [share.loc[origin].tolist() for origin in order]},
                    {"title.text": pattern_title,
                     "yaxis.title.text": "Share of origin's window arrivals (%)",
                     "yaxis.ticksuffix": "%", "yaxis.tickformat": ".0f",
                     "yaxis.autorange": True, "yaxis.rangemode": "tozero"}]},
                {"label": "Booking volume", "method": "update", "args": [
                    {"y": [origin_counts.loc[origin].tolist() for origin in order]},
                    {"title.text": volume_title, "yaxis.title.text": "Booking arrivals (count)",
                     "yaxis.ticksuffix": "", "yaxis.tickformat": ",d",
                     "yaxis.autorange": True, "yaxis.rangemode": "tozero"}]},
            ],
        }],
    )
    trend.update_xaxes(type="category", categoryorder="array", categoryarray=month_labels,
                       title="Arrival month", tickangle=-45, showgrid=False,
                       tickmode="array", tickvals=month_labels,
                       ticktext=pd.to_datetime(months).strftime("%B").tolist())
    trend.update_yaxes(title="Booking arrivals (count)" if show_volume else "Share of origin's window arrivals (%)",
                       ticksuffix="" if show_volume else "%", tickformat=",d" if show_volume else ".0f",
                       rangemode="tozero", gridcolor="#E4E8ED")
    trend.add_annotation(
        text=("Up to 6 largest origins shown initially; click legend entries to compare others."
              "<br>Each origin's percentages total 100% across the window. Bookings count retained rows."
              "<br>Partial months and future reservations reflect only the supplied analysis window."),
        x=0, y=-0.26, xref="paper", yref="paper", xanchor="left", yanchor="top",
        showarrow=False, align="left", font={"size": 12, "color": "#52606D"},
    )

    if not include_heatmap:
        return {"G_origin_trends": trend}

    # Put origins with similar peak timing next to each other; ties use volume.
    heat_order = sorted((origin for origin in order if origin != other),
                        key=lambda origin: (int(share.loc[origin].to_numpy().argmax()),
                                            -int(totals[origin])))
    if other in order:
        heat_order.append(other)
    display = share.reindex(heat_order)
    custom = [[[int(origin_counts.loc[origin, month]),
                (f"{medians.loc[origin, month]:.1f} nights"
                 if pd.notna(medians.loc[origin, month]) else "No arrivals")]
               for month in months] for origin in heat_order]
    # One shared scale for ALL rows, covering the actual range instead of 0-100.
    # No clipping or per-row color scaling: equal colors mean equal percentages.
    color_max = float(display.to_numpy().max())
    heat = go.Figure(go.Heatmap(
        x=month_labels, y=[labels[origin] for origin in heat_order],
        z=display.to_numpy(dtype=float), zmin=0, zmax=color_max,
        colorscale=CONTINUOUS_SCALE, xgap=2, ygap=2, hoverongaps=False,
        colorbar={"title": {"text": "Share (%)"}, "ticksuffix": "%", "thickness": 16},
        texttemplate="%{z:.1f}%" if len(months) <= 24 else None,
        textfont={"size": 11}, customdata=custom,
        hovertemplate=("<b>%{y}</b><br>%{x}"
                       "<br>Share of this origin's window arrivals: %{z:.1f}%"
                       "<br>Bookings arriving: %{customdata[0]:,.0f}"
                       "<br>Median stay: %{customdata[1]}<extra></extra>"),
    ))
    heat.update_layout(
        title={"text": ("G2. Arrival timing by origin"
                         "<br><sup>Origins ordered by peak month; darker cells indicate a larger share</sup>"),
               "x": 0.02, "y": 0.94, "yanchor": "top", "font": {"size": 21}},
        height=max(520, 46 * len(heat_order) + 260),
    )
    heat.update_xaxes(type="category", categoryorder="array", categoryarray=month_labels,
                      title="Arrival month", tickangle=-45)
    heat.update_yaxes(type="category", autorange="reversed", automargin=True)
    heat.add_annotation(
        text=(f"Shared color scale: 0 to {color_max:.1f}%. Each row totals 100% across the window."
              "<br>n = retained booking rows; Other / unknown combines smaller or unidentified origins."
              "<br>Partial months and future reservations reflect only the supplied analysis window."),
        x=0, y=-0.26, xref="paper", yref="paper", xanchor="left", yanchor="top",
        showarrow=False, align="left", font={"size": 12, "color": "#52606D"},
    )
    return {"G_origin_trends": trend, "G_origin_season": heat}


def _tier_origin_figure(d):
    """Show geographic customer mix within each tier; each nonempty bar totals 100%."""
    cohort = d["cohort"].copy()
    tiers = list(LOT_INVENTORY) + (["Unknown"] if cohort["Category"].eq("Unknown").any() else [])
    unknown = cohort["Origin"].eq("Unknown") | cohort["Origin"].str.startswith("Unknown state")
    ranked = cohort.loc[~unknown, "Origin"].value_counts().sort_index().sort_values(
        ascending=False, kind="stable")
    named_origins = ranked.head(max(1, min(int(TOP_TIER_ORIGINS), 5))).index.tolist()
    cohort["Origin group"] = cohort["Origin"].where(cohort["Origin"].isin(named_origins), "Other known origins")
    cohort.loc[unknown, "Origin group"] = "Unknown origin"
    origins = named_origins + [label for label in ["Other known origins", "Unknown origin"]
                              if cohort["Origin group"].eq(label).any()]
    detail = cohort.groupby(["Booking type", "Category", "Origin"]).size().rename("Booking arrivals").to_frame()
    detail["Share within booking type and tier (%)"] = (
        detail["Booking arrivals"] / detail["Booking arrivals"].groupby(level=[0, 1]).transform("sum") * 100)
    types = sorted(cohort["Booking type"].unique().tolist())
    # Select rentals only when the export explicitly calls the type "rental".
    # Other labels remain available verbatim; do not guess whether they are paid stays.
    default_type = "rental" if "rental" in types else None
    selections = [None] + types

    def title(selection):
        heading = "Who rents each lot tier?" if selection == "rental" else "Guest origins by lot tier"
        scope = "All included booking types (may include owners)" if selection is None else f"Booking type: {escape(selection)}"
        return f"3e. {heading}<br><sup>{scope} | U.S. states and international countries</sup>"

    def values(selection):
        sample = cohort if selection is None else cohort.loc[cohort["Booking type"].eq(selection)]
        counts = pd.crosstab(sample["Origin group"], sample["Category"]).reindex(
            index=origins, columns=tiers, fill_value=0)
        totals = counts.sum(axis=0)
        share = counts.div(totals.where(totals.ne(0)), axis=1) * 100
        custom = [[[int(counts.loc[origin, tier]), int(totals[tier]), float(share.loc[origin, tier])]
                   for tier in tiers] for origin in origins]
        ticks = [f"{tier}<br>n={int(totals[tier]):,}" + (" (no arrivals)" if totals[tier] == 0 else "")
                 for tier in tiers]
        return counts, share, custom, ticks

    counts, share, custom, ticks = values(default_type)
    fig = go.Figure()
    for i, origin in enumerate(origins):
        color = (UNKNOWN_COLOR if origin == "Unknown origin" else
                 "#AAAAAA" if origin == "Other known origins" else COLOR_SEQUENCE[i])
        fig.add_trace(go.Bar(x=tiers, y=share.loc[origin].tolist(), name=origin,
            marker={"color": color, "pattern": {"shape": BAR_PATTERNS[i]}},
            customdata=custom[i],
            hovertemplate=("<b>%{x}</b><br>Origin: %{fullData.name}"
                           "<br>Booking arrivals: %{customdata[0]:,}"
                           "<br>Total arrivals in this tier: %{customdata[1]:,}"
                           "<br>Share of this tier's arrivals: %{customdata[2]:.1f}%<extra></extra>")))
    buttons = []
    for selection in selections:
        _, selected_share, selected_custom, selected_ticks = values(selection)
        buttons.append({"label": "All included booking types" if selection is None else str(selection),
            "method": "update", "args": [
                {"y": [selected_share.loc[origin].tolist() for origin in origins],
                 "customdata": selected_custom},
                {"title.text": title(selection), "xaxis.ticktext": selected_ticks}]})
    fig.update_layout(title=title(default_type), barmode="stack", height=720,
        legend={"title": {"text": "Guest origin"}, "traceorder": "normal"},
        updatemenus=[{"buttons": buttons, "active": selections.index(default_type),
                      "x": 0, "y": 1.15, "xanchor": "left", "yanchor": "top"}])
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=tiers,
                     tickmode="array", tickvals=tiers, ticktext=ticks)
    fig.update_yaxes(range=[0, 100], ticksuffix="%")
    note = (f"Top {len(named_origins)} known origins across all included booking types; remaining known origins are grouped."
            "<br>Each nonempty bar totals 100%; n counts booking arrivals, not individual people. Hover for counts."
            "<br>The menu uses the export's booking-type labels. A smaller n gives a less stable customer profile.")
    if not d["tier_metrics_valid"]:
        reason = _tier_review_reason(d)
        note += "<br><b>Tier labels need review:</b> " + escape(reason)
        fig.update_layout(meta={"status": "Source tier labels; review required", "reason": reason})
    if cohort.empty:
        fig.add_annotation(text="No booking arrivals in the selected analysis window.",
            x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    fig.add_annotation(text=note, x=0, y=-0.26, xref="paper", yref="paper",
        xanchor="left", yanchor="top", showarrow=False, align="left", font={"size": 12})
    initial = counts.rename_axis(index="Origin group", columns="Lot tier").stack().rename("Booking arrivals").to_frame()
    initial["Share within tier (%)"] = share.rename_axis(index="Origin group", columns="Lot tier").stack()
    initial["Booking type selection"] = default_type or "All included booking types"
    return fig, detail, initial


def _occupant_group(booking_type):
    """Classify only explicit labels; never assume every non-owner is a guest."""
    normalized = re.sub(r"[_\s-]+", " ", str(booking_type).strip().casefold())
    if normalized == "overlapping types":
        return "Overlapping types"
    return BOOKING_OCCUPANT_MAP.get(normalized, "Other / unknown")


def _lot_occupancy_tables(d, perf):
    """Calculate the breakdown independently of either chart's rendering."""
    nights = d["nights"]
    counts = nights.groupby(["property_code", "Occupant group"]).size().unstack(fill_value=0)
    counts = counts.reindex(index=perf.index, columns=OCCUPANT_GROUPS, fill_value=0)
    shares = counts / len(d["days"]) * 100
    for group in OCCUPANT_GROUPS:
        perf[f"{group} nights"] = counts[group]
        perf[f"{group} occupancy (%)"] = shares[group]

    detail = counts.rename_axis(index="Lot", columns="Occupant group").stack().rename("Occupied nights").to_frame()
    detail["Booked occupancy (%)"] = shares.rename_axis(index="Lot", columns="Occupant group").stack()
    detail["Days covered"] = len(d["days"])
    detail["Category"] = detail.index.get_level_values("Lot").map(perf["Category"])
    unmatched = sorted(nights.loc[nights["Occupant group"].eq("Other / unknown"), "Booking type"].unique())
    if unmatched:
        d["notes"].append("3d leaves these booking types as Other / unknown: " + ", ".join(unmatched) +
                          ". Add verified labels to BOOKING_OCCUPANT_MAP to classify them.")
    if counts["Overlapping types"].sum():
        d["notes"].append("3d excludes nights with conflicting occupant groups from rental-only counts. "
                          "They count once in total occupancy under Overlapping types. "
                          "Different labels for the same group are combined before overlap detection.")
    return detail


def _lot_occupancy_figure(perf):
    """Top lots by overall occupancy, with each occupant group shown separately."""
    top = perf.loc[perf["Occupied nights"].gt(0)].sort_values(
        "Occupied nights", ascending=False, kind="stable").head(10).iloc[::-1]
    colors = [COLOR_SEQUENCE[0], COLOR_SEQUENCE[2], COLOR_SEQUENCE[1], UNKNOWN_COLOR, COLOR_SEQUENCE[3]]
    patterns = ["", ".", "/", "-", "x"]
    fig = go.Figure()
    for i, group in enumerate(OCCUPANT_GROUPS):
        custom = [[int(row[f"{group} nights"]), int(row["Occupied nights"]),
                   float(row["Booked occupancy (%)"]), row["Category"]] for _, row in top.iterrows()]
        fig.add_trace(go.Bar(x=top[f"{group} occupancy (%)"].tolist(), y=top.index.tolist(), name=group,
            orientation="h", marker={"color": colors[i], "pattern": {"shape": patterns[i]}},
            customdata=custom,
            hovertemplate=("<b>Lot %{y}</b><br>%{fullData.name}: %{x:.1f}% of covered nights"
                           "<br>This group: %{customdata[0]:,} nights"
                           "<br>All groups: %{customdata[1]:,} nights (%{customdata[2]:.1f}%)"
                           "<br>Lot tier: %{customdata[3]}<extra></extra>")))
    fig.update_layout(title=(f"3d-1. Top {len(top)} lots | overall booked occupancy"
                             "<br><sup>Rental, guest, and owner use shown separately</sup>"),
        barmode="stack", bargap=0.28, height=max(590, 38 * len(top) + 270),
        legend={"title": {"text": "Stay type"}, "orientation": "h", "y": 1.02, "yanchor": "bottom"})
    fig.update_xaxes(range=[0, 100], dtick=20, ticksuffix="%")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=top.index.tolist())
    note = ("Each segment = that stay type's unique occupied nights / days covered. Segments add to total occupancy."
            "<br>Owner use is separate from guest/rental demand. Booking types identify the groups; ownership is not inferred."
            "<br>Other / unknown and overlapping types remain separate; all identified lots are included in the CSV.")
    if top.empty:
        fig.add_annotation(text="No occupied lot-nights in the selected window.", x=0.5, y=0.5,
                           xref="paper", yref="paper", showarrow=False)
    fig.add_annotation(text=note, x=0, y=-0.20, xref="paper", yref="paper", xanchor="left",
                       yanchor="top", showarrow=False, align="left", font={"size": 12, "color": "#52606D"})
    return fig


def _rental_lot_figure(d):
    """Build a standalone chart directly from unique rental lot-nights."""
    rental_nights = d["nights"].loc[d["nights"]["Occupant group"].eq("Rental")]
    # Keep this calculation independent of the overall-occupancy chart.
    top = rental_nights.groupby("property_code").size().rename("Rental nights").to_frame()
    top.index.name = "Lot"
    top = top.sort_index().sort_values("Rental nights", ascending=False, kind="stable").head(10)
    top["Rental occupancy (%)"] = top["Rental nights"] / len(d["days"]) * 100
    top["Category"] = top.index.map(lambda lot: d["categories"].get(lot, "Unknown"))
    top.insert(0, "Rank", range(1, len(top) + 1))
    display = top.iloc[::-1]
    fig = go.Figure(go.Bar(
        x=display["Rental nights"].tolist(), y=display.index.tolist(), orientation="h",
        name="Rental nights", marker_color=COLOR_SEQUENCE[0],
        text=[f"{int(value):,} nights" for value in display["Rental nights"]],
        textposition="outside", cliponaxis=False,
        customdata=display[["Rank", "Rental occupancy (%)", "Category"]].values.tolist(),
        hovertemplate=("<b>Lot %{y}</b><br>Rental rank: %{customdata[0]}"
                       "<br>Rental nights: %{x:,}"
                       "<br>Rental occupancy: %{customdata[1]:.1f}% of covered nights"
                       "<br>Lot tier: %{customdata[2]}<extra></extra>")))
    fig.update_layout(
        title=(f"3d-2. Top {len(top)} lots | RENTAL NIGHTS ONLY"
               "<br><sup>Unique nights from rental bookings in the analysis window</sup>"),
        height=max(520, 40 * len(top) + 230), showlegend=False, bargap=0.28)
    axis_max = max(1, float(top["Rental nights"].max()) * 1.18) if not top.empty else 1
    fig.update_xaxes(range=[0, axis_max], tickformat=",d")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=display.index.tolist())
    fig.add_annotation(
        text=("Rental bookings only; repeated rental records on the same lot and night count once."
              "<br>Owner stays, generic guest labels, unknown types, and conflicts between groups are excluded."),
        x=0, y=-0.22, xref="paper", yref="paper", xanchor="left", yanchor="top",
        showarrow=False, align="left", font={"size": 12, "color": "#52606D"})
    if top.empty:
        labels = d["booking_type_audit"].index.get_level_values("Booking type").unique().tolist()
        labels_text = ", ".join(map(str, labels)) or "No stays overlap the selected window"
        reason = "No rental nights identified. Booking types in the window: " + labels_text
        d["notes"].append(reason + ". See booking_type_audit.csv; add verified rental labels to BOOKING_OCCUPANT_MAP.")
        fig.update_layout(title="3d-2. RENTAL NIGHTS ONLY | no rental nights identified",
                          meta={"status": "No rental nights identified", "reason": reason})
        fig.add_annotation(text="No rental nights identified in this window.<br>Booking types: " + escape(labels_text[:180]),
                           x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    return fig, top


def prepare_data(raw, *, start=None, end=None, as_of=None, booking_types=None,
                 lot_categories=None, status_column=None, included_statuses=None):
    """Prepare the single source of truth used by every statistic and figure."""
    notes = []
    required = {"property_code", "start_date", "end_date"}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    b = raw.drop(columns=["_nights"], errors="ignore").copy()
    for column in b.select_dtypes(include=["object", "string"]).columns:
        b[column] = _clean(b[column])
    b["property_code"] = _clean(b["property_code"])
    # Remove exact duplicate export rows before derived fields are introduced.
    exact = b.duplicated()
    if exact.any():
        notes.append(f"Removed {int(exact.sum()):,} exact duplicate export rows.")
        b = b.loc[~exact].copy()
    if booking_types is not None:
        if "booking_type" not in b:
            raise ValueError("booking_type is required for the requested filter.")
        allowed = {str(v).strip().casefold() for v in booking_types}
        b = b.loc[_clean(b["booking_type"]).str.casefold().isin(allowed)].copy()
        notes.append("All charts use booking types: " + ", ".join(map(str, booking_types)))
    else:
        notes.append("All supplied booking types are included, including owners if present.")
    if included_statuses is not None:
        if not status_column or status_column not in b:
            raise ValueError("Set STATUS_COLUMN to apply INCLUDED_STATUSES.")
        allowed = {str(v).strip().casefold() for v in included_statuses}
        b = b.loc[_clean(b[status_column]).str.casefold().isin(allowed)].copy()
    else:
        notes.append("No booking-status filter is applied. Confirm cancellations and blocks are excluded in the source or configure the filter.")
    for col in ["start_date", "end_date"]:
        b[col] = _dates(b[col])
    invalid = b["property_code"].isna() | b["start_date"].isna() | b["end_date"].isna()
    invalid |= b["end_date"].le(b["start_date"])
    if invalid.any():
        notes.append(f"Excluded {int(invalid.sum()):,} rows with missing lots or invalid stay dates.")
    b = b.loc[~invalid].reset_index(drop=True)
    if b.empty:
        raise ValueError("No valid included booking records remain.")
    b["Stay nights"] = (b["end_date"] - b["start_date"]).dt.days
    if "trip_nights" in b:
        mismatch = pd.to_numeric(b["trip_nights"], errors="coerce").ne(b["Stay nights"])
        if mismatch.any():
            notes.append(f"{int(mismatch.sum()):,} trip_nights values differ from checkout minus check-in. ALL charts now use date-based nights; verify the source field definitions.")
    if "trip_confirmation_number" in b:
        ids = _clean(b["trip_confirmation_number"])
        repeated = ids.notna() & ids.duplicated(keep=False)
        if repeated.any():
            notes.append(f"{ids.loc[repeated].nunique():,} confirmation IDs span multiple retained rows. Arrivals count rows (possibly multiple lots or updates), not unique reservations or people. Resolve these before interpreting absolute demand.")
    start = pd.Timestamp(start if start is not None else b["start_date"].min()).normalize()
    end = pd.Timestamp(end if end is not None else b["end_date"].max()).normalize()
    as_of = (pd.Timestamp(as_of).normalize() if as_of is not None else
             pd.Timestamp.now(tz="America/Los_Angeles").normalize().tz_localize(None))
    if pd.isna(start) or pd.isna(end) or end <= start or pd.isna(as_of):
        raise ValueError("Provide valid dates, with an exclusive end later than start.")
    days = pd.date_range(start, end - pd.Timedelta(days=1), freq="D")
    months = pd.period_range(start, end - pd.Timedelta(days=1), freq="M").astype(str).tolist()

    # Infer a category only from an unambiguous named tier, never from lot numbers.
    overrides = {str(k).strip(): _category(v) for k, v in (lot_categories or {}).items()}
    if any(value is None for value in overrides.values()):
        raise ValueError("LOT_CATEGORIES values must be Bronze, Silver, Gold, or Diamond.")
    candidate = (b["property_area_groups"].map(_category) if "property_area_groups" in b
                 else pd.Series(None, index=b.index, dtype="object"))
    pairs = pd.DataFrame({"Lot": b["property_code"], "Category": candidate}).dropna()
    conflicts = pairs.groupby("Lot")["Category"].nunique()
    unresolved = set(conflicts[conflicts.gt(1)].index) - set(overrides)
    if unresolved:
        raise ValueError(f"{len(unresolved)} lots have conflicting tier labels. Resolve them in LOT_CATEGORIES.")
    categories = pairs.drop_duplicates("Lot").set_index("Lot")["Category"].to_dict()
    categories.update(overrides)
    b["Category"] = b["property_code"].map(categories).fillna("Unknown")
    b["Booking type"] = (_clean(b["booking_type"]).str.casefold().fillna("Unknown")
                         if "booking_type" in b else "Unknown")
    # Classify labels before resolving overlaps so rental aliases agree.
    b["Occupant group"] = b["Booking type"].map(_occupant_group)
    b["Source"] = (_clean(b["booking_source"]).fillna("Unknown")
                   if "booking_source" in b else "Unknown")
    b["Lead time (days)"] = float("nan")
    if "booked_at" in b:
        b["Lead time (days)"] = (b["start_date"] - _dates(b["booked_at"])).dt.days
        negative = b["Lead time (days)"].lt(0)
        if negative.any():
            notes.append(f"Excluded {int(negative.sum()):,} negative lead times from lead-time statistics only.")
            b.loc[negative, "Lead time (days)"] = float("nan")

    # Normalize geography BEFORE aggregating so aliases merge in every plot.
    cc = coco.CountryConverter()
    country = (_clean(b["guest_address_country"]) if "guest_address_country" in b
               else pd.Series(pd.NA, index=b.index, dtype="string"))
    lookup = {v: cc.convert(names=v, to="ISO3", not_found="Unknown")
              for v in country.dropna().unique()}
    b["Country code"] = country.map(lookup).fillna("Unknown")
    country_names = {code: cc.convert(names=code, to="name_short", not_found=code)
                     for code in b["Country code"].unique() if code != "Unknown"}
    b["Country"] = b["Country code"].map(country_names).fillna("Unknown")
    states = {name.casefold(): code for name, code in US_STATE_ABBR.items()}
    states.update({code.casefold(): code for code in US_STATE_ABBR.values()})
    states.update({c.casefold(): c for c in ["PR", "VI", "GU", "AS", "MP"]})
    state = (_clean(b["guest_address_state"]).str.casefold().map(states)
             if "guest_address_state" in b else pd.Series(pd.NA, index=b.index))
    b["State code"] = state.fillna("Unknown")
    state_names = {v: k for k, v in US_STATE_ABBR.items()}
    state_names.update({"PR": "Puerto Rico", "VI": "U.S. Virgin Islands", "GU": "Guam",
                        "AS": "American Samoa", "MP": "Northern Mariana Islands"})
    b["State"] = state.map(state_names).fillna("Unknown state")
    b["Origin"] = b["Country"]
    us = b["Country code"].eq("USA")
    b.loc[us, "Origin"] = b.loc[us, "State"] + ", US"
    b["Arrival month"] = b["start_date"].dt.strftime("%Y-%m")
    cohort = b.loc[b["start_date"].ge(start) & b["start_date"].lt(end)].copy()
    active = b.loc[b["start_date"].lt(end) & b["end_date"].gt(start)].copy()
    booking_type_audit = active.groupby(["Booking type", "Occupant group"]).size().rename(
        "Booking rows overlapping window").to_frame()
    known_lots = sorted(set(active["property_code"]) | set(overrides))
    if len(known_lots) > TOTAL_LOTS:
        raise ValueError(f"Found {len(known_lots)} lots but inventory is {TOTAL_LOTS}; review lot IDs or the inventory assumption.")
    inventory_check, lot_diagnostics = _inventory_diagnostics(b, known_lots, categories, overrides)
    mismatched = inventory_check.loc[inventory_check["Excess lot IDs"].gt(0)]
    tier_inventory_valid = mismatched.empty
    for category, row in mismatched.iterrows():
        notes.append(
            f"INVENTORY MISMATCH: identified {int(row['Identified lot IDs'])} distinct {category} lot IDs; "
            f"supplied capacity is {int(row['Supplied lots'])}. The supplied inventory is unchanged. "
            "Tier occupancy and arrivals-per-lot comparisons are withheld while other charts continue. "
            "See inventory_check.csv and lot_inventory_diagnostics.csv in the output folder."
        )
    if not tier_inventory_valid:
        notes.append("Review tier labels, lot-ID aliases, and historical category changes. No lot IDs were merged, dropped, or reassigned. Resort-wide occupied-night totals still assume each property_code identifies one physical lot.")
    notes.append("Capacity assumes all 158 lots were in service throughout the window. No closures or rental-pool availability have been supplied.")
    if len(known_lots) < TOTAL_LOTS:
        notes.append(f"Only {len(known_lots)} lot IDs are identified. Resort/tier denominators still use the full inventory; individual-lot charts cover known IDs only.")
    if end > as_of:
        notes.append("Window includes current/future dates. These are reservations on the books, not verified completed stays.")
    notes.append("Empty months inside the selected window mean zero records in this export; verify that the export has complete date coverage.")

    records = []
    for row in active.itertuples():
        for night in pd.date_range(max(row.start_date, start), min(row.end_date, end) - pd.Timedelta(days=1)):
            records.append((row.property_code, night, b.loc[row.Index, "Booking type"],
                            b.loc[row.Index, "Occupant group"]))
    expanded = pd.DataFrame(records, columns=["property_code", "night_date", "Booking type", "Occupant group"])
    expanded["night_date"] = pd.to_datetime(expanded["night_date"])
    # An overlap contributes only one occupied lot-night, regardless of its source rows.
    keys = ["property_code", "night_date"]
    overlaps = int(expanded.duplicated(keys).sum())
    if overlaps:
        notes.append(f"Found {overlaps:,} overlapping lot-night rows. Every occupancy plot counts each lot-night once; arrival and full-stay statistics retain the source records.")
    if expanded.empty:
        nights = expanded.copy()
    else:
        grouped = expanded.groupby(keys, sort=False)
        nights = grouped[["Booking type", "Occupant group"]].first().reset_index()
        conflict_keys = grouped[["Booking type", "Occupant group"]].nunique().gt(1).rename(
            columns={"Booking type": "Type conflict", "Occupant group": "Group conflict"}).reset_index()
        nights = nights.merge(conflict_keys, on=keys, validate="one_to_one")
        nights.loc[nights["Type conflict"], "Booking type"] = "Overlapping types"
        nights.loc[nights["Group conflict"], "Occupant group"] = "Overlapping types"
        nights = nights.drop(columns=["Type conflict", "Group conflict"])
    nights["Category"] = nights["property_code"].map(categories).fillna("Unknown")
    nights["Month"] = nights["night_date"].dt.strftime("%Y-%m")
    mapped_all = not nights["Category"].eq("Unknown").any()
    tier_metrics_valid = mapped_all and tier_inventory_valid
    if not mapped_all:
        notes.append("Some occupied lots have no unambiguous Bronze/Silver/Gold/Diamond mapping. Tier occupancy is withheld; supply LOT_CATEGORIES or correct property_area_groups.")

    daily = pd.DataFrame(index=days)
    daily.index.name = "Date"
    daily["Occupied lots"] = nights.groupby("night_date").size().reindex(days, fill_value=0)
    daily["Capacity lots"] = TOTAL_LOTS
    daily["Booked occupancy (%)"] = daily["Occupied lots"] / TOTAL_LOTS * 100
    daily["Arrivals"] = cohort.groupby("start_date").size().reindex(days, fill_value=0)
    daily["Departures"] = b.groupby("end_date").size().reindex(days, fill_value=0)
    monthly = pd.DataFrame(index=pd.Index(months, name="Month"))
    monthly["Days covered"] = daily.groupby(daily.index.strftime("%Y-%m")).size().reindex(months)
    monthly["Calendar days"] = pd.to_datetime(monthly.index).days_in_month
    monthly["Occupied lot-nights"] = nights.groupby("Month").size().reindex(months, fill_value=0)
    monthly["Capacity lot-nights"] = TOTAL_LOTS * monthly["Days covered"]
    monthly["Booked occupancy (%)"] = monthly["Occupied lot-nights"] / monthly["Capacity lot-nights"] * 100
    monthly["Arrivals"] = cohort.groupby("Arrival month").size().reindex(months, fill_value=0)
    monthly["Arrivals per day"] = monthly["Arrivals"] / monthly["Days covered"]
    los = cohort.groupby("Arrival month")["Stay nights"].agg(["mean", "median"])
    monthly["Mean stay (nights)"] = los["mean"].reindex(months)
    monthly["Median stay (nights)"] = los["median"].reindex(months)
    month_end = pd.to_datetime(monthly.index) + pd.offsets.MonthBegin(1)
    monthly["Complete historical month"] = monthly["Days covered"].eq(monthly["Calendar days"]) & (month_end <= as_of)
    monthly["Period status"] = "Complete historical month"
    monthly.loc[monthly["Days covered"].lt(monthly["Calendar days"]), "Period status"] = "Partial analysis month"
    monthly.loc[month_end > as_of, "Period status"] = "Current/future on books"
    # Avoid declaring partial/future months off-peak solely because they are unfinished.
    observed = monthly.loc[monthly["Complete historical month"], "Booked occupancy (%)"]
    monthly["Demand band"] = "Partial / on books"
    if len(observed) >= 3 and observed.nunique() > 1:
        low, high = observed.quantile([1 / 3, 2 / 3])
        monthly.loc[observed.index, "Demand band"] = observed.map(
            lambda x: "Lower" if x <= low else "Middle" if x <= high else "Higher")
    else:
        monthly.loc[observed.index, "Demand band"] = "Historical"
    if daily["Occupied lots"].gt(TOTAL_LOTS).any():
        raise ValueError("Occupied lot counts exceed the supplied resort capacity.")
    if tier_metrics_valid:
        for category, capacity in LOT_INVENTORY.items():
            if nights.loc[nights["Category"].eq(category)].groupby("night_date").size().gt(capacity).any():
                raise ValueError(f"Daily {category} occupancy exceeds capacity; verify mappings.")
    return dict(bookings=b, cohort=cohort, nights=nights, daily=daily, monthly=monthly,
                start=start, end=end, as_of=as_of, days=days, months=months,
                categories=categories, known_lots=known_lots, mapped_all=mapped_all,
                tier_inventory_valid=tier_inventory_valid, tier_metrics_valid=tier_metrics_valid,
                inventory_check=inventory_check, lot_inventory_diagnostics=lot_diagnostics,
                booking_type_audit=booking_type_audit, notes=notes)


def _validate_diesel(frame):
    frame = frame.rename(columns={"observation_date": "month", "DATE": "month",
                                  "GASDESM": "diesel_usd_per_gallon"})
    required = ["month", "diesel_usd_per_gallon"]
    if not set(required).issubset(frame.columns):
        raise ValueError("Diesel CSV needs month,diesel_usd_per_gallon (monthly US dollars per gallon).")
    data = frame[required].copy()
    data["month"] = pd.to_datetime(data["month"], errors="coerce").dt.strftime("%Y-%m")
    data["diesel_usd_per_gallon"] = pd.to_numeric(data["diesel_usd_per_gallon"], errors="coerce")
    if data["month"].isna().any() or data["month"].duplicated().any():
        raise ValueError("Diesel dates must be valid with exactly one observation per month.")
    values = data["diesel_usd_per_gallon"]
    if values.notna().sum() == 0 or values.dropna().le(0).any() or values.isin([float("inf"), -float("inf")]).any():
        raise ValueError("Diesel prices must be positive finite dollars per gallon, or missing.")
    return data.set_index("month").sort_index()


def load_diesel_prices(path=None, fetch_online=True):
    if path is not None:
        return _validate_diesel(pd.read_csv(path)), f"Supplied monthly diesel CSV: {Path(path).name}"
    if fetch_online:
        try:
            request = Request(DIESEL_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(request, timeout=15) as response:
                frame = pd.read_csv(response, encoding="utf-8-sig")
            return _validate_diesel(frame), "EIA national monthly diesel prices via FRED GASDESM (downloaded this run)"
        except Exception as exc:
            reason = type(exc).__name__
    else:
        reason = "online fetch disabled"
    frame = pd.DataFrame({"month": list(DIESEL_SNAPSHOT),
                          "diesel_usd_per_gallon": list(DIESEL_SNAPSHOT.values())})
    return _validate_diesel(frame), f"EIA snapshot released {DIESEL_SNAPSHOT_RELEASE}; {reason}. Prices outside the snapshot remain missing."


def _tier_review_reason(d):
    """Explain the actual mapping problem from this run, without guessing fixes."""
    check = d["inventory_check"]
    reasons = [f"{category}: {int(row['Identified lot IDs'])} distinct IDs / "
               f"{int(row['Supplied lots'])} supplied lots"
               for category, row in check.loc[check["Excess lot IDs"].gt(0)].iterrows()]
    unknown = sum(d["categories"].get(lot) not in LOT_INVENTORY for lot in d["known_lots"])
    if unknown:
        reasons.append(f"{unknown} identified lot IDs have no verified tier")
    return "; ".join(reasons) or "Lot-to-tier mapping needs review"


AXIS_TITLES = {
    "1a_monthly_occupancy": ("Month of stay", "Booked occupancy (% of 158 lots)"),
    "1c_monthly_stay": ("Arrival month", "Full stay length (nights)"),
    "1d_nights_and_stay": ("Month of stay", "Occupied lot-nights (bars)"),
    "3a_category_arrivals": ("Lot tier", "Booking arrivals (count)"),
    "3a_category_arrivals_per_lot": ("Lot tier", "Booking arrivals per inventory lot"),
    "3c_category_stay": ("Lot tier", "Mean full stay length (nights)"),
    "3d_top_lots": ("Booked occupancy (% of covered nights)", "Lot ID"),
    "3d_rental_nights": ("Rental nights (count)", "Lot ID"),
    "3e_tier_origin_mix": ("Lot tier (n = booking arrivals)", "Share of this tier's booking arrivals (%)"),
    "A_calendar": ("Week starting Monday", "Day of week"),
    "B_lot_month": ("Month of stay", "Lot ID"),
    "C_stay_contribution": ("Full stay length band (nights)", "Share (%)"),
    "D_lead_time": ("Arrival month", "Booking lead time (days before arrival)"),
    "E_sources": ("", "Booking source"),
    "F_category_trend": ("Month of stay", "Booked occupancy (% of tier capacity)"),
    "F_category_spread": ("Lot tier", "Booked occupancy (% of covered nights)"),
    "G_origin_trends": ("Arrival month", "Share of this origin's arrivals (%)"),
    "G_origin_season": ("Arrival month", "Guest origin"),
    "H_guest_frequency": ("Visits per identified guest (distinct arrival dates)", "Identified guests (count)"),
    "H_repeat_nights": ("Observed guest return status", "Share of full-stay booked lot-nights (%)"),
    "H_repeat_stays": ("Observed guest return status", "Full visit length (nights)"),
    "I_diesel_comparison": ("Month", ""),
    "J_channel_by_tier": ("Share of this tier's booking arrivals (%)", "Lot tier"),
    "J_channel_by_distance": ("Share of this origin group's booking arrivals (%)", "Origin distance group"),
}


def _style_chart(key, fig, d):
    """Use explicit units and distinguish series without depending on color alone."""
    if key in AXIS_TITLES:
        x_title, y_title = AXIS_TITLES[key]
        if key == "G_origin_trends" and (fig.layout.meta or {}).get("origin_view") == "volume":
            y_title = "Booking arrivals (count)"
        fig.update_xaxes(title_text=x_title, title_standoff=16, automargin=True)
        fig.update_yaxes(title_text=y_title, title_standoff=16, automargin=True)
        if x_title in {"Month of stay", "Arrival month"} and not key.startswith("G_"):
            fig.update_xaxes(type="category", categoryorder="array", categoryarray=d["months"], tickangle=-45)
    if key == "1d_nights_and_stay":
        fig.update_yaxes(title_text="Mean full stay (nights; line)", secondary_y=True)
    elif key == "C_stay_contribution":
        fig.update_yaxes(title_text="Share of booking arrivals (%)", row=1, col=1)
        fig.update_yaxes(title_text="Share of full-stay lot-nights (%)", row=1, col=2)
    elif key == "E_sources":
        for col, title in enumerate(["Booking arrivals (count)", "Full-stay booked<br>lot-nights",
                                     "Median full stay (nights)"], 1):
            fig.update_xaxes(title_text=title, row=1, col=col)
    elif key == "I_distant_diesel_comparison":
        fig.update_xaxes(title_text="Arrival month")
        fig.update_yaxes(title_text="Booking arrivals (stacked bars)", secondary_y=False)
        fig.update_yaxes(title_text="U.S. diesel price (USD / US gallon)", secondary_y=True)
        fig.update_layout(margin={"l": 100, "r": 110, "t": 155, "b": 165})
    elif key == "I_diesel_comparison":
        # Both panels share one monthly axis; labels belong only at the bottom.
        fig.update_xaxes(title_text=None, showticklabels=False, row=1, col=1)
        fig.update_xaxes(title_text="Month of arrival / diesel observation", row=2, col=1)
        fig.update_yaxes(title_text="Booking arrivals (count)", row=1, col=1)
        fig.update_yaxes(title_text="Diesel price (USD / US gallon)", row=2, col=1)
        fig.update_layout(margin={"l": 110, "r": 60, "t": 120, "b": 110})
    elif key == "3d_top_lots":
        fig.update_layout(margin={"l": 100, "r": 65, "t": 145, "b": 150})
    elif key == "3d_rental_nights":
        fig.update_layout(margin={"l": 100, "r": 80, "t": 110, "b": 150})
    elif key == "3e_tier_origin_mix":
        fig.update_layout(margin={"l": 100, "r": 240, "t": 150, "b": 190})
    elif key in {"J_channel_by_tier", "J_channel_by_distance"}:
        fig.update_layout(margin={"l": 185, "r": 225, "t": 160, "b": 190})
    if not d["tier_metrics_valid"]:
        if key == "F_category_trend":
            fig.update_yaxes(title_text="Booked lot-nights (source tier labels)", rangemode="tozero")
            fig.update_layout(margin={"b": 180}, height=650)
    for i, trace in enumerate(fig.data):
        color = COLOR_SEQUENCE[i % len(COLOR_SEQUENCE)]
        category_index = list(CATEGORY_COLORS).index(trace.name) if trace.name in CATEGORY_COLORS else i
        if trace.type in {"bar", "histogram", "box", "scatter"} and trace.marker.color is None:
            trace.marker.color = CATEGORY_COLORS.get(trace.name, color)
        if trace.type in {"bar", "histogram"}:
            trace.marker.line.update(color=TEXT_COLOR, width=0.7)
            if len(fig.data) > 1 and trace.marker.pattern.shape is None:
                trace.marker.pattern.shape = BAR_PATTERNS[category_index % len(BAR_PATTERNS)]
        if trace.type == "scatter" and trace.mode and "lines" in trace.mode:
            if trace.line.color is None:
                trace.line.color = CATEGORY_COLORS.get(trace.name, color)
            trace.line.width = 3
            trace.line.dash = LINE_DASHES[category_index % len(LINE_DASHES)]
            trace.marker.update(symbol=MARKER_SYMBOLS[category_index % len(MARKER_SYMBOLS)], size=8,
                                color=trace.line.color, line={"color": TEXT_COLOR, "width": 0.6})
        if trace.type == "box":
            trace.line.width = 2
            trace.marker.symbol = MARKER_SYMBOLS[category_index % len(MARKER_SYMBOLS)]
        if trace.type == "heatmap":
            trace.colorscale = CONTINUOUS_SCALE
    if key == "3a_category_arrivals":
        fig.update_layout(legend_title_text="Arrival group")
    if key in {"3a_category_arrivals_per_lot",
               "3c_category_stay", "F_category_trend", "F_category_spread"}:
        fig.update_layout(legend_title_text="Lot tier")
    if key == "1a_monthly_occupancy":
        fig.update_layout(legend_title_text="Demand level within window")
    if key == "1d_nights_and_stay":
        fig.update_layout(legend_title_text="Booking type / stay statistic")


def _nights_and_stay_figure(d):
    """Use distinct occupied lot-nights and the full stay lengths of arrivals."""
    nights, monthly, months = d["nights"], d["monthly"], d["months"]
    # Retain the requested bar/line overlay, but deduplicate its occupied nights.
    f = make_subplots(specs=[[{"secondary_y": True}]])
    by_type = nights.groupby(["Month", "Booking type"]).size().unstack(fill_value=0).reindex(months, fill_value=0)
    for i, booking_type in enumerate(by_type.columns):
        f.add_trace(go.Bar(x=months, y=by_type[booking_type].tolist(), name=str(booking_type).replace("_", " ").title(),
            marker_color=COLOR_SEQUENCE[i % len(COLOR_SEQUENCE)],
            hovertemplate="%{x}<br>%{y:,} occupied lot-nights<extra>%{fullData.name}</extra>"), secondary_y=False)
    f.add_trace(go.Scatter(x=months, y=monthly["Mean stay (nights)"].tolist(), mode="lines+markers",
        name="Mean full stay of arrivals", line={"color": TEXT_COLOR, "width": 3}, connectgaps=False,
        customdata=monthly[["Arrivals"]].to_numpy(),
        hovertemplate="%{x}<br>Mean stay: %{y:.1f} nights<br>Arrivals: %{customdata[0]}<extra></extra>"), secondary_y=True)
    f.update_layout(title=f"1d. Monthly occupied lot-nights and mean stay — {_year_label(months)}", barmode="stack", hovermode="x unified")
    f.update_yaxes(title_text="Occupied lot-nights (bars)", rangemode="tozero", secondary_y=False)
    f.update_yaxes(title_text="Mean stay (nights; line)", rangemode="tozero", showgrid=False, secondary_y=True)
    return f, by_type


def _format_analytics_figure(key, fig, d):
    """Apply shared labels, colors, and margins without recomputing data."""
    months = d["months"]
    fig.update_layout(template="plotly_white", font={"family": "Arial", "size": 13, "color": TEXT_COLOR},
                      colorway=COLOR_SEQUENCE, paper_bgcolor="white", plot_bgcolor="white",
                      margin={"l": 100, "r": 65, "t": 110, "b": 100},
                      hoverlabel={"namelength": -1})
    if fig.layout.height is None:
        fig.update_layout(height=550)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    if key not in {"I_diesel_comparison", "I_distant_diesel_comparison", "G_origin_trends", "G_origin_season"}:
        for axis in fig.select_xaxes():
            if axis.title.text in {"Month", "Arrival month"}:
                axis.update(type="category", categoryorder="array", categoryarray=months, tickangle=-45)
    _style_chart(key, fig, d)
    if key in {"1c_monthly_stay", "1d_nights_and_stay", "D_lead_time"}:
        fig.update_xaxes(tickmode="array", tickvals=months,
                         ticktext=pd.to_datetime(months).strftime("%B").tolist())
    if key == "G_origin_trends":
        fig.update_layout(margin={"l": 100, "r": 250, "t": 150, "b": 165})
    elif key == "G_origin_season":
        fig.update_layout(margin={"l": 250, "r": 110, "t": 105, "b": 165})
    elif key == "1d_nights_and_stay":
        fig.update_layout(legend={"orientation": "h", "y": 1.02, "yanchor": "bottom"}, margin={"t": 150})
    elif key == "3a_category_arrivals":
        fig.update_layout(margin={"t": 180, "b": 145})


def _year_label(months):
    """Keep the year in the title while month ticks contain names only."""
    years = sorted({str(month)[:4] for month in months})
    return years[0] if len(years) == 1 else f"{years[0]}–{years[-1]}"


def _tier_arrivals_breakdown(d):
    """Count cleaned arrival rows by tier; retain all unknown booking labels."""
    cohort = d["cohort"]
    # Rentals and explicitly labeled guests form the requested guest group.
    # Do not infer occupancy type from the lot ID or treat all non-owners as guests.
    group_map = {"Rental": "Guests / renters", "Guest": "Guests / renters",
                 "Owner": "Owners"}
    groups = ["Guests / renters", "Owners", "Other / unknown"]
    c = cohort[["Category", "Booking type", "Occupant group"]].copy()
    c["Arrival group"] = c["Occupant group"].map(group_map).fillna("Other / unknown")
    has_unknown = cohort["Category"].eq("Unknown").any() or d["nights"]["Category"].eq("Unknown").any()
    tiers = list(LOT_INVENTORY) + (["Unknown"] if has_unknown else [])
    counts = c.groupby(["Category", "Arrival group"]).size().unstack(fill_value=0)
    counts = counts.reindex(index=tiers, columns=groups, fill_value=0).astype(int)
    counts.index.name = "Lot tier"
    counts.columns.name = None
    counts["Total arrivals"] = counts[groups].sum(axis=1)
    # The audit lets the dashboard explain exactly how source labels were grouped.
    audit = c.groupby(["Booking type", "Occupant group", "Arrival group"]).size().rename(
        "Booking arrivals").to_frame()
    return counts, audit


def _tier_arrivals_figure(d):
    """Build 3a with a stacked breakdown and a dropdown for each arrival group."""
    breakdown, audit = _tier_arrivals_breakdown(d)
    groups = ["Guests / renters", "Owners", "Other / unknown"]
    fig = go.Figure()
    colors = [COLOR_SEQUENCE[0], COLOR_SEQUENCE[1], UNKNOWN_COLOR]
    patterns = ["", "/", "."]
    for group, color, pattern in zip(groups, colors, patterns):
        values = breakdown[group].tolist()
        fig.add_trace(go.Bar(
            x=breakdown.index.tolist(), y=values, name=group,
            marker={"color": color, "pattern": {"shape": pattern}},
            text=[str(value) if value else "" for value in values], textposition="auto",
            hovertemplate="Lot tier: %{x}<br>%{fullData.name}: %{y:,} arrivals<extra></extra>",
            visible=True,
        ))
    title = f"3a. Arrivals by lot tier — {_year_label(d['months'])}"
    review = ("<br><sup>Source tier labels; inventory mismatch requires review</sup>"
              if not d["tier_inventory_valid"] else "")
    filters = {}
    for selection in ["All arrivals"] + groups:
        total = int(breakdown["Total arrivals" if selection == "All arrivals" else selection].sum())
        filters[selection] = {
            "visible": [selection == "All arrivals" or group == selection for group in groups],
            "title": f"{title}<br><sup>{selection} | {total:,} booking arrivals</sup>{review}",
        }
    fig.update_layout(
        title=filters["All arrivals"]["title"], barmode="stack",
        legend_title_text="Arrival group",
        meta={"tier_arrival_filters": filters},
        updatemenus=[{
            "type": "dropdown", "direction": "down", "x": 0, "y": 1.13,
            "xanchor": "left", "yanchor": "bottom", "showactive": True, "active": 0,
            "buttons": [
                {"label": selection, "method": "update", "args": [
                    {"visible": settings["visible"]},
                    {"title.text": settings["title"], "yaxis.autorange": True}]}
                for selection, settings in filters.items()
            ],
        }],
    )
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=breakdown.index.tolist())
    fig.update_yaxes(rangemode="tozero", tickformat=",d")
    fig.add_annotation(
        text=("Guests / renters combines explicit Guest and Rental labels; owners are separate."
              "<br>Other / unknown retains unrecognized labels. Arrivals count booking rows, not people."),
        x=0, y=-0.23, xref="paper", yref="paper", xanchor="left", yanchor="top",
        showarrow=False, align="left", font={"size": 12, "color": "#52606D"},
    )
    return fig, breakdown, audit


def filter_tier_arrivals(figure, selection="All arrivals"):
    """Return a separate 3a view for a Streamlit selectbox; preserve the cached figure.

    This only changes trace visibility, so choosing a group does not repeat
    CSV cleaning or booking aggregation. The filter applies to 3a only.
    """
    options = (figure.layout.meta or {}).get("tier_arrival_filters", {})
    if selection not in options:
        raise ValueError(f"Choose an arrival group from {list(options)}.")
    settings = options[selection]
    view = go.Figure(figure)
    for trace, visible in zip(view.data, settings["visible"]):
        trace.visible = visible
    view.update_layout(title_text=settings["title"])
    view.update_yaxes(autorange=True)
    # Streamlit supplies its own selectbox, so remove the duplicate Plotly menu.
    view.layout.updatemenus = ()
    return view


def _lead_time_figure(d):
    """Create D from valid nonnegative lead times; return None if unavailable."""
    lead = d["cohort"].dropna(subset=["Lead time (days)"])
    if lead.empty:
        return None, pd.DataFrame(columns=["count", "median", "mean"])
    fig = px.box(lead, x="Arrival month", y="Lead time (days)", points="outliers",
        category_orders={"Arrival month": d["months"]},
        title=f"D. Booking lead time by arrival month — {_year_label(d['months'])}")
    summary = lead.groupby("Arrival month")["Lead time (days)"].agg(["count", "median", "mean"])
    return fig, summary


def _origin_arrival_tables(d):
    """Use the same origin selection and monthly aggregation in both entry points."""
    cohort, months = d["cohort"], d["months"]
    totals = cohort["Origin"].value_counts()
    eligible = totals.index.to_series().ne("Unknown") & ~totals.index.to_series().str.startswith("Unknown state")
    top = totals.loc[totals.ge(MIN_ORIGIN_BOOKINGS) & eligible].head(TOP_ORIGINS).index
    c = cohort[["Origin", "Arrival month", "Stay nights"]].copy()
    c["Origin group"] = c["Origin"].where(c["Origin"].isin(top), "Other / unknown")
    counts = c.groupby(["Origin group", "Arrival month"]).size().unstack(fill_value=0).reindex(columns=months, fill_value=0)
    medians = c.groupby(["Origin group", "Arrival month"])["Stay nights"].median().unstack().reindex(index=counts.index, columns=months)
    return counts, medians


def build_dashboard_charts(raw, *, start="2025-01-01", end="2026-01-01", as_of=None,
                           booking_types=None, lot_categories=None, status_column=None,
                           included_statuses=None):
    """Build only 1d, 3a, D, and G1 for an embedded dashboard.

    Call this from a function decorated with Streamlit's st.cache_data.
    Cleaning and aggregation happen once per CSV/filter combination. This
    entry point does not fetch diesel prices, export files, display charts,
    or generate the other analytics figures. 'end' is exclusive.
    """
    d = prepare_data(raw, start=start, end=end, as_of=as_of, booking_types=booking_types,
                     lot_categories=lot_categories, status_column=status_column,
                     included_statuses=included_statuses)
    figures, tables = {}, {}
    figures["1d_nights_and_stay"], tables["nights_by_booking_type"] = _nights_and_stay_figure(d)
    (figures["3a_category_arrivals"], tables["tier_arrivals_breakdown"],
     tables["tier_arrivals_booking_type_audit"]) = _tier_arrivals_figure(d)
    lead_fig, lead_table = _lead_time_figure(d)
    if lead_fig is not None:
        figures["D_lead_time"] = lead_fig
        tables["lead_time"] = lead_table
    else:
        d["notes"].append("D skipped: no valid nonnegative booking lead times.")
    if not d["cohort"].empty:
        counts, medians = _origin_arrival_tables(d)
        figures.update(_origin_trend_figures(counts, medians, default_view="volume", include_heatmap=False))
        tables["origin_counts"] = counts
    else:
        d["notes"].append("G1 skipped: no arrivals in the selected window.")
    for key, fig in figures.items():
        _format_analytics_figure(key, fig, d)
    tables["monthly"] = d["monthly"]
    tables["inventory_check"] = d["inventory_check"]
    return {"figures": figures, "tables": tables, "notes": d["notes"],
            "window": f"{d['start']:%Y-%m-%d} through {d['end'] - pd.Timedelta(days=1):%Y-%m-%d}"}


def build_analytics(raw, *, start=None, end=None, as_of=None, booking_types=None,
                    lot_categories=None, guest_id_col=None, status_column=None,
                    included_statuses=None, diesel_data=None, diesel_source=None):
    px.defaults.color_discrete_sequence = COLOR_SEQUENCE
    px.defaults.color_continuous_scale = CONTINUOUS_SCALE
    d = prepare_data(raw, start=start, end=end, as_of=as_of, booking_types=booking_types,
                     lot_categories=lot_categories, status_column=status_column,
                     included_statuses=included_statuses)
    figures, tables = {}, {}
    b, cohort, nights = d["bookings"], d["cohort"], d["nights"]
    daily, monthly, months = d["daily"], d["monthly"], d["months"]
    days_count = len(d["days"])
    m = monthly.reset_index()
    window = f"{d['start']:%Y-%m-%d} through {d['end'] - pd.Timedelta(days=1):%Y-%m-%d}"
    notes = d["notes"]
    inventory = pd.Series(LOT_INVENTORY, name="Lots").rename_axis("Category").to_frame()
    inventory["Share of inventory (%)"] = inventory["Lots"] / TOTAL_LOTS * 100
    tables["inventory"] = inventory
    tables["inventory_check"] = d["inventory_check"]
    tables["lot_inventory_diagnostics"] = d["lot_inventory_diagnostics"]
    tables["booking_type_audit"] = d["booking_type_audit"]

    # 1. Use occupancy rates to remove unequal month length from demand comparisons.
    figures["1a_monthly_occupancy"] = px.bar(m, x="Month", y="Booked occupancy (%)", color="Demand band",
        color_discrete_map=DEMAND_COLORS,
        category_orders={"Demand band": ["Lower", "Middle", "Higher", "Historical", "Partial / on books"]},
        hover_data=["Occupied lot-nights", "Capacity lot-nights", "Days covered", "Period status"],
        title="1a. Monthly booked occupancy | full 158-lot inventory")
    figures["1a_monthly_occupancy"].update_yaxes(
        range=[0, RESORT_OCCUPANCY_DISPLAY_MAX], dtick=10, ticksuffix="%")
    figures["1c_monthly_stay"] = px.line(m, x="Month", y=["Mean stay (nights)", "Median stay (nights)"],
        markers=True, hover_data=["Arrivals", "Period status"],
        labels={"value": "Full stay length (nights)", "variable": "Statistic"},
        title="1c. Mean and median stay by arrival month — 2025")
    figures["1c_monthly_stay"].update_traces(connectgaps=False)
    figures["1c_monthly_stay"].update_yaxes(rangemode="tozero")
    figures["1d_nights_and_stay"], tables["nights_by_booking_type"] = _nights_and_stay_figure(d)

    # 2. Keep geographic aggregates for CSV exports; country/state charts removed.
    country_counts = cohort.groupby(["Country code", "Country"]).size().rename("Arrivals").reset_index()
    states = cohort.loc[cohort["Country code"].eq("USA")].groupby(["State code", "State"]).size().rename("Arrivals").reset_index()
    unknown_country = int(cohort["Country code"].eq("Unknown").sum())
    unknown_state = int((cohort["Country code"].eq("USA") & cohort["State code"].eq("Unknown")).sum())
    notes.append(f"Geography coverage: {unknown_country} arrivals have unknown countries; {unknown_state} U.S. arrivals have unknown states. These remain included in geographic tables and the Other / unknown origin group.")
    if "guest_address_postal_code" in cohort:
        postal = _clean(cohort["guest_address_postal_code"]).str.upper()
        valid = postal.notna() & ~postal.isin(["NAN", "NONE", "NULL", "N/A", "UNKNOWN"])
        # Distinguish identical postal strings from different countries; retain leading zeros.
        origin_postal = cohort.loc[valid, "Country"] + " | " + postal.loc[valid]
        zips = origin_postal.value_counts().rename_axis("Country / postal code").rename("Arrivals").to_frame()
        if not zips.empty:
            tables["postal_codes"] = zips
    tables["country_arrivals"], tables["state_arrivals"] = country_counts, states

    # 3/F. Tier capacity uses the provided inventory, not distinct booked lot IDs.
    has_unknown = cohort["Category"].eq("Unknown").any() or nights["Category"].eq("Unknown").any()
    category_order = list(LOT_INVENTORY) + (["Unknown"] if has_unknown else [])
    tier = cohort.groupby("Category").agg(Arrivals=("Stay nights", "size"),
        Mean_stay=("Stay nights", "mean"), Median_stay=("Stay nights", "median")).reindex(category_order)
    tier["Arrivals"] = tier["Arrivals"].fillna(0).astype(int)
    tier["Inventory lots"] = pd.Series(LOT_INVENTORY)
    tier["Arrivals per inventory lot"] = (tier["Arrivals"] / tier["Inventory lots"]
                                          if d["tier_metrics_valid"] else float("nan"))
    tier["Occupied lot-nights"] = nights.groupby("Category").size().reindex(category_order, fill_value=0)
    tier["Capacity lot-nights"] = tier["Inventory lots"] * days_count
    tier["Booked occupancy (%)"] = (tier["Occupied lot-nights"] / tier["Capacity lot-nights"] * 100
                                    if d["tier_metrics_valid"] else float("nan"))
    tier["Inventory check"] = d["inventory_check"]["Status"].reindex(category_order).fillna("Unknown category")
    (figures["3a_category_arrivals"], tables["tier_arrivals_breakdown"],
     tables["tier_arrivals_booking_type_audit"]) = _tier_arrivals_figure(d)
    if d["tier_metrics_valid"]:
        figures["3a_category_arrivals_per_lot"] = px.bar(tier.reset_index(), x="Category", y="Arrivals per inventory lot",
            color="Category", color_discrete_map=CATEGORY_COLORS, title="3a. Arrivals per inventory lot | fairer tier comparison")
    if not cohort.empty:
        figures["3c_category_stay"] = px.bar(tier.reset_index(), x="Category", y="Mean_stay", color="Category",
            color_discrete_map=CATEGORY_COLORS, labels={"Mean_stay": "Mean full stay (nights)", "Median_stay": "Median full stay (nights)"},
            hover_data=["Median_stay", "Arrivals"], title="3c. Mean stay by lot tier | arriving bookings")
    if not d["tier_inventory_valid"]:
        for key in ["3c_category_stay"]:
            if key in figures:
                figures[key].update_layout(title=figures[key].layout.title.text + "<br><sup>As labeled in source; tier inventory mismatch requires review</sup>")
    lots = d["known_lots"]
    perf = pd.DataFrame(index=pd.Index(lots, name="Lot"))
    perf["Occupied nights"] = nights.groupby("property_code").size().reindex(lots, fill_value=0)
    perf["Booked occupancy (%)"] = perf["Occupied nights"] / days_count * 100
    perf["Arrivals"] = cohort.groupby("property_code").size().reindex(lots, fill_value=0)
    perf["Category"] = pd.Series(d["categories"]).reindex(lots).fillna("Unknown")
    tables["lot_occupancy_by_occupant"] = _lot_occupancy_tables(d, perf)
    figures["3d_top_lots"] = _lot_occupancy_figure(perf)
    figures["3d_rental_nights"], tables["top_rental_lots"] = _rental_lot_figure(d)
    tables["category_summary"], tables["lot_summary"] = tier, perf
    figures["3e_tier_origin_mix"], tables["tier_origin_detail"], tables["tier_origin_display"] = _tier_origin_figure(d)

    # A. Calendar cells outside the analysis window remain missing, not zero.
    cal_data = daily.copy()
    cal_data["Week"] = (cal_data.index - pd.to_timedelta(cal_data.index.dayofweek, unit="D")).strftime("%Y-%m-%d")
    cal_data["Weekday"] = cal_data.index.dayofweek
    cal_data["Hover"] = [f"{day:%Y-%m-%d}<br>Booked lots: {int(row['Occupied lots'])} / {TOTAL_LOTS}"
                         f"<br>Booking arrivals: {int(row['Arrivals'])}<br>Departures: {int(row['Departures'])}"
                         for day, row in daily.iterrows()]
    cal = cal_data.pivot(index="Weekday", columns="Week", values="Booked occupancy (%)").reindex(range(7))
    hovers = cal_data.pivot(index="Weekday", columns="Week", values="Hover").reindex(index=range(7), columns=cal.columns)
    cal.index = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    figures["A_calendar"] = _heatmap(cal, "A. Daily booked occupancy | 158 lots", "Occupancy (%)", True,
        hovers.to_numpy(), "%{customdata}<br>Booked occupancy: %{z:.1f}%<extra></extra>")
    figures["A_calendar"].update_xaxes(title="Week beginning Monday")
    figures["A_calendar"].update_traces(zmin=0, zmax=RESORT_OCCUPANCY_DISPLAY_MAX,
        colorbar={"tickmode": "array", "tickvals": list(range(0, RESORT_OCCUPANCY_DISPLAY_MAX + 1, 10)),
                  "ticksuffix": "%"})
    lot_month = nights.groupby(["property_code", "Month"]).size().unstack(fill_value=0).reindex(index=lots, columns=months, fill_value=0)
    lot_month = lot_month.div(monthly["Days covered"], axis=1) * 100
    if lots:
        lot_month = lot_month.reindex(perf.sort_values("Booked occupancy (%)", ascending=False).index)
        figures["B_lot_month"] = _heatmap(lot_month, "B. Monthly booked occupancy of identified lots", "Occupancy (%)", True,
            hover="Lot %{y}<br>%{x}<br>Booked occupancy: %{z:.1f}%<extra></extra>")
    tables["lot_month_occupancy"] = lot_month

    # C. Full-stay nights describe the arrival cohort, not in-window occupancy.
    if not cohort.empty:
        stay_labels = ["1-3 nights", "4-7 nights", "8-14 nights", "15-29 nights", "30+ nights"]
        c = cohort.copy()
        c["Stay category"] = pd.cut(c["Stay nights"], [0, 3, 7, 14, 29, float("inf")], labels=stay_labels)
        stay = c.groupby("Stay category", observed=False).agg(Arrivals=("Stay nights", "size"), Nights=("Stay nights", "sum"))
        f = make_subplots(rows=1, cols=2, subplot_titles=["Share of booking arrivals", "Share of full-stay booked nights"])
        for i, col in enumerate(["Arrivals", "Nights"], 1):
            f.add_trace(go.Bar(x=stay_labels, y=stay[col] / stay[col].sum() * 100, customdata=stay[col],
                name=col, hovertemplate="%{x}<br>%{y:.1f}%<br>Total: %{customdata}<extra></extra>"), row=1, col=i)
        f.update_layout(title="C. Short versus extended stays | arrival cohort", showlegend=False)
        f.update_yaxes(title="Share (%)", range=[0, 100])
        figures["C_stay_contribution"], tables["stay_categories"] = f, stay
        lead_fig, lead_table = _lead_time_figure(d)
        if lead_fig is not None:
            figures["D_lead_time"], tables["lead_time"] = lead_fig, lead_table
        else:
            notes.append("D skipped: no valid nonnegative booking lead times.")
        if "booking_source" in b:
            source = cohort.groupby("Source").agg(Arrivals=("Stay nights", "size"), Nights=("Stay nights", "sum"),
                Median_stay=("Stay nights", "median"), Median_lead=("Lead time (days)", "median")).sort_values("Arrivals")
            f = make_subplots(rows=1, cols=3, shared_yaxes=True, subplot_titles=["Booking arrivals", "Full-stay nights", "Median stay (nights)"])
            for i, col in enumerate(["Arrivals", "Nights", "Median_stay"], 1):
                f.add_trace(go.Bar(y=source.index.tolist(), x=source[col], orientation="h", name=col,
                    customdata=source["Median_lead"], hovertemplate="%{y}<br>%{x}<br>Median lead: %{customdata:.1f} days<extra></extra>"), row=1, col=i)
            f.update_layout(title="E. Booking-source volume and stay patterns", showlegend=False,
                            height=max(500, 35 * len(source) + 200))
            figures["E_sources"], tables["sources"] = f, source
        else:
            notes.append("E skipped: booking_source is missing.")
    tier_month_nights = nights.groupby(["Category", "Month"]).size().unstack(fill_value=0).reindex(
        index=category_order, columns=months, fill_value=0)
    tables["category_month_nights"] = tier_month_nights
    if d["tier_metrics_valid"]:
        tier_month = tier_month_nights.div(pd.Series(LOT_INVENTORY), axis=0).div(monthly["Days covered"], axis=1) * 100
        trend = tier_month.rename_axis("Category").reset_index().melt(id_vars="Category", var_name="Month", value_name="Booked occupancy (%)")
        figures["F_category_trend"] = px.line(trend, x="Month", y="Booked occupancy (%)", color="Category", markers=True,
            color_discrete_map=CATEGORY_COLORS, title="F1. Monthly booked occupancy by lot tier")
        figures["F_category_trend"].update_yaxes(range=[0, 100], ticksuffix="%")
        tables["category_month_occupancy"] = tier_month
    else:
        trend = tier_month_nights.rename_axis("Category").reset_index().melt(
            id_vars="Category", var_name="Month", value_name="Booked lot-nights")
        fig = px.line(trend, x="Month", y="Booked lot-nights", color="Category", markers=True,
            color_discrete_map=CATEGORY_COLORS,
            title="F1. Monthly booked lot-nights by source tier<br><sup>Occupancy rates unavailable: tier mapping needs review</sup>")
        reason = _tier_review_reason(d)
        fig.update_layout(meta={"status": "Source counts only; tier rates withheld", "reason": reason})
        fig.add_annotation(x=0, y=-0.28, xref="paper", yref="paper", xanchor="left", yanchor="top",
            align="left", showarrow=False, font={"size": 12},
            text=("Counts use unverified source tiers and are not adjusted for tier size."
                  "<br>" + escape(reason) + "<br>Correct the CSV or LOT_CATEGORIES to restore occupancy percentages."))
        figures["F_category_trend"] = fig
        # Replace any table left by an earlier valid run with missing rates.
        tables["category_month_occupancy"] = pd.DataFrame(
            float("nan"), index=pd.Index(LOT_INVENTORY, name="Category"), columns=months)
    # A distribution excluding never-booked lots is selection-biased. Require the full roster.
    complete_roster = d["tier_metrics_valid"] and len(perf) == TOTAL_LOTS and all(perf["Category"].eq(c).sum() == n for c, n in LOT_INVENTORY.items())
    if complete_roster:
        figures["F_category_spread"] = px.box(perf.reset_index(), x="Category", y="Booked occupancy (%)", color="Category",
            points="all", hover_data=["Lot"], color_discrete_map=CATEGORY_COLORS,
            category_orders={"Category": list(LOT_INVENTORY)}, title="F2. Occupancy spread across all lots in each tier")
        figures["F_category_spread"].update_yaxes(range=[0, 100], ticksuffix="%")
    else:
        notes.append("F2 withheld: an all-lot tier distribution requires all 158 lot IDs and their categories, including zero-booking lots.")

    # G. Retain the prior seasonal comparison, using the common cleaned cohort.
    if not cohort.empty:
        counts, medians = _origin_arrival_tables(d)
        figures.update(_origin_trend_figures(counts, medians))
        tables["origin_counts"] = counts
        tables["origin_share"] = counts.div(counts.sum(axis=1), axis=0) * 100

    # H. Collapse simultaneous multi-lot arrivals before counting visits per guest.
    if guest_id_col is not None:
        if guest_id_col not in b:
            raise ValueError(f"Verified guest ID column is missing: {guest_id_col}")
        h = b.copy()
        h["Guest"] = _clean(h[guest_id_col])
        if "email" in guest_id_col.casefold():
            h["Guest"] = h["Guest"].str.casefold()
        h = h.dropna(subset=["Guest"])
        visits = h.groupby(["Guest", "start_date"], as_index=False).agg(end_date=("end_date", "max"))
        first_end = visits.groupby("Guest")["end_date"].min()
        v = visits.loc[visits["start_date"].ge(d["start"]) & visits["start_date"].lt(d["end"])].copy()
        if not v.empty:
            v["Visit status"] = "No earlier completed visit observed"
            returned = v["Guest"].map(first_end).le(v["start_date"])
            v.loc[returned, "Visit status"] = "Returning in supplied history"
            v["Stay nights"] = (v["end_date"] - v["start_date"]).dt.days
            frequency = v.groupby("Guest").size().clip(upper=4).value_counts().reindex([1, 2, 3, 4], fill_value=0)
            figures["H_guest_frequency"] = px.bar(x=["1", "2", "3", "4+"], y=frequency.to_numpy(),
                labels={"x": "Distinct arrival dates per identified guest", "y": "Identified guests"}, title="H1. Observed visits per identified guest")
            tagged = h.loc[h["start_date"].ge(d["start"]) & h["start_date"].lt(d["end"])].merge(
                v[["Guest", "start_date", "Visit status"]], on=["Guest", "start_date"], validate="many_to_one")
            contribution = tagged.groupby("Visit status")["Stay nights"].sum().rename("Full-stay lot-nights").to_frame()
            contribution["Share (%)"] = contribution["Full-stay lot-nights"] / contribution["Full-stay lot-nights"].sum() * 100
            figures["H_repeat_nights"] = px.bar(contribution.reset_index(), x="Visit status", y="Share (%)",
                hover_data=["Full-stay lot-nights"], title="H2. Full-stay booked nights by observed return status")
            figures["H_repeat_stays"] = px.box(v, x="Visit status", y="Stay nights", points=False,
                title="H3. Visit length by observed return status")
            tables["repeat_contribution"] = contribution
            notes.append(f"H uses {len(tagged):,}/{len(cohort):,} arrival rows with verified guest IDs. A visit groups one guest's simultaneous arrivals; return status uses the supplied history only.")
    else:
        notes.append("H skipped: set GUEST_ID_COLUMN only after verifying it identifies the actual guest.")

    _add_diesel_figures(d, figures, tables, diesel_data, diesel_source)
    _add_booking_channel_figures(d, figures, tables)
    tables["daily"], tables["monthly"] = daily, monthly
    for key, fig in figures.items():
        _format_analytics_figure(key, fig, d)
    index_rows = []
    for number, (key, fig) in enumerate(figures.items(), 1):
        metadata = fig.layout.meta or {}
        index_rows.append({"Plot number": number, "Chart ID": key,
            "Title": re.sub("<[^>]+>", " ", fig.layout.title.text).strip(),
            "Status": metadata.get("status", "Available"), "Reason": metadata.get("reason", "")})
    tables["chart_index"] = pd.DataFrame(index_rows).set_index("Plot number")
    return dict(figures=figures, tables=tables, notes=notes, data=d, window=window)


def _add_diesel_figures(d, figures, tables, diesel_data, diesel_source):
    if diesel_data is None:
        diesel_data, diesel_source = load_diesel_prices(DIESEL_CSV_PATH, FETCH_DIESEL_ONLINE)
    else:
        diesel_data = _validate_diesel(diesel_data.reset_index() if "month" not in diesel_data.columns else diesel_data)
        diesel_source = diesel_source or "Supplied monthly US diesel prices"
    comparison = d["monthly"].copy()
    comparison["Diesel ($/gal)"] = diesel_data["diesel_usd_per_gallon"].reindex(comparison.index)
    # Never place a price into months later than the supplied data-as-of date.
    comparison.loc[comparison.index > d["as_of"].strftime("%Y-%m"), "Diesel ($/gal)"] = float("nan")
    dates = pd.to_datetime(comparison.index)
    f = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.15,
        subplot_titles=["Total booking arrivals each month", "U.S. monthly diesel price (EIA)"])
    f.add_trace(go.Bar(x=dates, y=comparison["Arrivals"], name="Booking arrivals",
        marker_color=[COLOR_SEQUENCE[0] if full else "#AAAAAA" for full in comparison["Complete historical month"]],
        marker_pattern_shape=["" if full else "/" for full in comparison["Complete historical month"]],
        customdata=comparison[["Days covered", "Arrivals per day", "Period status"]].to_numpy(),
        hovertemplate="%{x|%b %Y}<br>Booking arrivals: %{y:,}<br>Days covered: %{customdata[0]}"
                      "<br>Arrivals/day: %{customdata[1]:.2f}<br>%{customdata[2]}<extra></extra>"), row=1, col=1)
    f.add_trace(go.Scatter(x=dates, y=comparison["Diesel ($/gal)"], mode="lines+markers", connectgaps=False,
        name="Diesel ($/US gal)", line={"color": COLOR_SEQUENCE[1], "width": 3},
        hovertemplate="%{x|%b %Y}<br>Diesel: $%{y:.3f}/US gal<extra></extra>"), row=2, col=1)
    f.update_layout(title="I1. Total booking arrivals and diesel prices | aligned monthly periods", height=730,
                    showlegend=False, hovermode="x unified")
    f.update_yaxes(title_text="Booking arrivals", rangemode="tozero", row=1, col=1)
    f.update_yaxes(title_text="Diesel ($/US gal)", rangemode="tozero", tickprefix="$", row=2, col=1)
    # Explicit ticks keep every month visible. A second line for the year avoids
    # diagonal labels in a one-year view; longer windows retain every month.
    month_labels = [f"{date:%b}<br>{date:%Y}" for date in dates]
    axis_range = [dates[0] - pd.Timedelta(days=17), dates[-1] + pd.Timedelta(days=17)]
    f.update_xaxes(type="date", range=axis_range, tickmode="array", tickvals=dates.tolist(),
        ticktext=month_labels, tickangle=0 if len(dates) <= 18 else -45,
        tickfont={"size": 12 if len(dates) <= 18 else 10}, ticks="outside", ticklen=5,
        showgrid=True, gridcolor="#E9EDF2", showline=True, linecolor="#CCD3DC", automargin=True)
    f.update_xaxes(showticklabels=False, title_text=None, row=1, col=1)
    f.update_xaxes(showticklabels=True, title_text="Month", row=2, col=1)
    figures["I_diesel_comparison"] = f
    missing = int(comparison["Diesel ($/gal)"].isna().sum())
    d["notes"].append(diesel_source)
    d["notes"].append(f"Diesel coverage: {len(comparison)-missing}/{len(comparison)} plotted months have prices; missing/future prices remain gaps.")
    d["notes"].append("Diesel is a national benchmark, not each guest's actual fuel cost. Any association is unadjusted for seasonality, booking lead time, marketing, and other factors; it is not evidence of causation.")
    d["diesel_source"] = diesel_source
    tables["diesel_comparison"] = comparison
    _add_distant_diesel_figure(d, figures, tables, comparison)


def _state_distance_miles(point):
    """Great-circle distance to the configured Vegas reference (haversine)."""
    lat1, lon1 = map(radians, LAS_VEGAS_LAT_LON)
    lat2, lon2 = map(radians, point)
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 3958.7613 * 2 * asin(sqrt(min(1.0, max(0.0, a))))


def _classify_origin_distance(cohort):
    """Use the same state-point proxy for every distance-based comparison."""
    threshold = float(DISTANT_MIN_MILES)
    if not isfinite(threshold) or threshold <= 0:
        raise ValueError("DISTANT_MIN_MILES must be a positive finite number.")
    cohort = cohort.copy()
    distances = {state: _state_distance_miles(point) for state, point in US_STATE_POINTS.items()}
    country = cohort["Country code"].fillna("Unknown")
    state = cohort["State code"].copy()
    # Territory country codes stay in the U.S. group instead of being international.
    territory = country.isin(US_TERRITORY_CODES)
    state.loc[territory] = country.loc[territory].map(US_TERRITORY_CODES)
    domestic = country.eq("USA") | territory
    international = country.ne("Unknown") & ~domestic
    cohort["State-point distance (miles)"] = state.map(distances).where(domestic)
    far = domestic & cohort["State-point distance (miles)"].ge(threshold)
    near = domestic & cohort["State-point distance (miles)"].lt(threshold)
    cohort["Distance group"] = "Unknown origin"
    cohort.loc[near, "Distance group"] = "Nearby U.S."
    cohort.loc[far, "Distance group"] = "Distant U.S."
    cohort.loc[international, "Distance group"] = "International"
    return cohort


def _add_distant_diesel_figure(d, figures, tables, all_comparison):
    """One booking per arrival; international and distant U.S. are disjoint."""
    cohort = _classify_origin_distance(d["cohort"])
    threshold = float(DISTANT_MIN_MILES)
    unknown_label = "Unclassified origin (excluded)"
    near_label = "U.S. below distance cutoff (excluded)"
    cohort["Distance group"] = cohort["Distance group"].replace(
        {"Nearby U.S.": near_label, "Unknown origin": unknown_label})
    groups = ["International", "Distant U.S.", near_label, unknown_label]
    counts = (cohort.groupby(["Arrival month", "Distance group"]).size().unstack(fill_value=0)
              .reindex(index=d["months"], columns=groups, fill_value=0))
    comparison = all_comparison[["Days covered", "Calendar days", "Complete historical month",
                                 "Period status", "Diesel ($/gal)"]].copy()
    for group in groups:
        comparison[group] = counts[group]
    comparison["Selected arrivals"] = comparison["International"] + comparison["Distant U.S."]
    comparison["All arrivals"] = all_comparison["Arrivals"]
    comparison["Selected arrivals per day"] = comparison["Selected arrivals"] / comparison["Days covered"]
    comparison["Distance cutoff (miles)"] = threshold
    comparison["Classified origin (%)"] = (
        100 * (comparison["All arrivals"] - comparison[unknown_label]) /
        comparison["All arrivals"].where(comparison["All arrivals"].gt(0)))
    dates = pd.to_datetime(comparison.index)
    selected_total = int(comparison["Selected arrivals"].sum())
    unknown_total = int(comparison[unknown_label].sum())
    f = make_subplots(specs=[[{"secondary_y": True}]])
    custom = comparison[["Selected arrivals", "All arrivals", unknown_label,
                         "Days covered", "Period status"]].to_numpy()
    for group, label, color, pattern in [
        ("International", "International arrivals", COLOR_SEQUENCE[0], ""),
        ("Distant U.S.", f"U.S. arrivals: {threshold:,.0f}+ mi proxy", COLOR_SEQUENCE[2], "/"),
    ]:
        f.add_trace(go.Bar(x=dates, y=comparison[group], name=label,
            marker={"color": color, "pattern": {"shape": pattern}}, customdata=custom,
            hovertemplate=("%{x|%b %Y}<br>" + label + ": %{y:,}"
                "<br>Combined selected arrivals: %{customdata[0]:,}"
                "<br>All arrivals before geographic filter: %{customdata[1]:,}"
                "<br>Unclassified/excluded: %{customdata[2]:,}"
                "<br>Days covered: %{customdata[3]}<br>%{customdata[4]}<extra></extra>")), secondary_y=False)
    f.add_trace(go.Scatter(x=dates, y=comparison["Diesel ($/gal)"], mode="lines+markers",
        name="U.S. diesel price (right axis)", connectgaps=False,
        line={"color": COLOR_SEQUENCE[4], "width": 3},
        hovertemplate="%{x|%b %Y}<br>U.S. diesel: $%{y:.3f}/US gal<extra></extra>"), secondary_y=True)
    f.update_layout(
        title=("I3. International and distant U.S. arrivals vs. diesel prices"
               f"<br><sup>{threshold:,.0f}+ straight-line miles from a state reference point | "
               f"{selected_total:,} selected arrivals | {unknown_total:,} unclassified/excluded</sup>"),
        barmode="stack", height=720, hovermode="x unified",
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        meta={"distance_cutoff_miles": threshold, "selected_arrivals": selected_total,
              "unclassified_arrivals": unknown_total})
    f.update_xaxes(type="date", tickmode="array", tickvals=dates.tolist(),
        ticktext=[f"{date:%b}<br>{date:%Y}" for date in dates],
        tickangle=0 if len(dates) <= 18 else -45,
        range=[dates[0] - pd.Timedelta(days=17), dates[-1] + pd.Timedelta(days=17)])
    f.update_yaxes(rangemode="tozero", secondary_y=False)
    f.update_yaxes(rangemode="tozero", tickprefix="$", tickformat=".2f", showgrid=False, secondary_y=True)
    # Both scales include zero; their heights/crossings are not a statistical result.
    partial = comparison.loc[~comparison["Complete historical month"]]
    for month in pd.to_datetime(partial.index):
        f.add_vrect(x0=month - pd.Timedelta(days=14), x1=month + pd.Timedelta(days=14), fillcolor="#AAAAAA",
                    opacity=0.12, line_width=0, layer="below")
    f.add_annotation(x=0, y=-0.23, xref="paper", yref="paper", xanchor="left", showarrow=False,
        align="left", font={"size": 11}, text=(
            "Bars count booking/lot-stay arrivals, not people; current booking-type filters apply (may include owners)."
            "<br>State distance is a proxy, not driving mileage. Unknown origins excluded; shaded months are partial/on books."
            "<br>Diesel: national EIA benchmark. Separate units/scales; visual alignment does not establish causation."))
    if selected_total == 0:
        f.add_annotation(x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                         text="No qualifying arrivals with the current geography filters.")
    figures["I_distant_diesel_comparison"] = f
    tables["distant_diesel_comparison"] = comparison
    audit = cohort.groupby(["Country code", "Country", "State code", "Distance group"], dropna=False).agg(
        Arrivals=("Arrival month", "size"),
        **{"State-point distance (miles)": ("State-point distance (miles)", "first")})
    tables["distant_origin_audit"] = audit
    d["notes"].append(
        f"I3 geography: international origins OR U.S. state-point distance >= {threshold:,.0f} miles from Las Vegas; "
        f"{selected_total:,}/{len(cohort):,} arrivals selected, {unknown_total:,} unclassified/excluded. "
        "Groups are mutually exclusive; missing countries are never assumed international. U.S. territories are domestic. "
        "State points can misclassify individual addresses near the cutoff. Home address does not establish the trip's "
        "starting location, route, mode of transport, or fuel purchased. "
        "See distant_origin_audit.csv for counts and distances; change DISTANT_MIN_MILES to adjust the cutoff.")
    d["notes"].append(f"I3 state-point sources: {STATE_POINT_SOURCE} ; {TERRITORY_POINT_SOURCE}")


def _booking_channel(source):
    """Identify channels only from explicit source labels, never booking types."""
    if pd.isna(source):
        return "Unknown"
    key = re.sub(r"[_\s-]+", " ", str(source).strip().casefold())
    if key in {"", "unknown", "nan", "none", "null", "n/a", "na", "not specified"}:
        return "Unknown"
    return BOOKING_CHANNEL_ALIASES.get(key, "Other sources")


def _channel_comparison_figure(cohort, dimension, groups, channels, heading, labels,
                               extra_note, default_selection):
    """Normalize within each tier/origin group and keep counts in every hover."""
    selections = {
        "Rental bookings": cohort.loc[cohort["Occupant group"].eq("Rental")],
        "All included booking types": cohort,
    }
    details = {}

    def values(selection):
        sample = selections[selection]
        counts = sample.groupby([dimension, "Booking channel"]).size().unstack(fill_value=0)
        counts = counts.reindex(index=groups, columns=channels, fill_value=0)
        totals = counts.sum(axis=1)
        shares = counts.div(totals.where(totals.gt(0)), axis=0) * 100
        data = {"x": [], "text": [], "customdata": []}
        for channel in channels:
            data["x"].append([float(v) if pd.notna(v) else None for v in shares[channel]])
            data["text"].append([f"{v:.0f}%" if pd.notna(v) and v >= 6 else ""
                                 for v in shares[channel]])
            data["customdata"].append([[int(counts.loc[group, channel]), int(totals[group]), selection]
                                       for group in groups])
        ticks = [f"{escape(labels.get(group, group))}<br>n={int(totals[group]):,}" for group in groups]
        note = ("Each nonempty bar totals 100%; n counts booking/lot-stay arrivals, not people."
                "<br>Unknown channels remain in the denominator. Generic online sources are not assumed to be app bookings."
                "<br>" + extra_note)
        annotations = [{"text": note, "x": 0, "y": -0.25, "xref": "paper", "yref": "paper",
                        "xanchor": "left", "yanchor": "top", "showarrow": False,
                        "align": "left", "font": {"size": 11, "color": "#52606D"}}]
        if sample.empty:
            annotations.append({"text": "No arrivals for this booking selection in the analysis window.",
                                "x": 0.5, "y": 0.5, "xref": "paper", "yref": "paper", "showarrow": False})
        elif not sample["Booking channel"].eq("App").any():
            annotations[0]["text"] += "<br>No source labels mapped to App in this selection; review channel_source_audit.csv."
        detail = counts.rename_axis(index=dimension, columns="Booking channel").stack().rename("Booking arrivals").to_frame()
        detail["Group arrivals"] = detail.index.get_level_values(dimension).map(totals)
        detail["Share within group (%)"] = detail["Booking arrivals"].div(
            detail["Group arrivals"].where(detail["Group arrivals"].gt(0))) * 100
        details[selection] = detail
        layout = {"title.text": f"{heading}<br><sup>{selection} | {len(sample):,} booking arrivals</sup>",
                  "yaxis.ticktext": ticks, "annotations": annotations}
        return data, layout

    data, layout = values(default_selection)
    fig = go.Figure()
    for i, channel in enumerate(channels):
        fig.add_trace(go.Bar(
            x=data["x"][i], y=groups, orientation="h", name=channel,
            text=data["text"][i], textposition="inside", insidetextanchor="middle",
            insidetextfont={"color": "white" if channel in {"App", "Unknown"} else TEXT_COLOR, "size": 12},
            marker={"color": BOOKING_CHANNEL_COLORS[channel],
                    "pattern": {"shape": BOOKING_CHANNEL_PATTERNS[channel], "fillmode": "overlay", "solidity": 0.15}},
            customdata=data["customdata"][i],
            hovertemplate=("<b>%{y}</b><br>%{fullData.name}: %{x:.1f}%"
                           "<br>Channel arrivals: %{customdata[0]:,}"
                           "<br>Total arrivals in this group: %{customdata[1]:,}"
                           "<br>%{customdata[2]}<extra></extra>")))
    buttons = []
    for selection in selections:
        payload, selected_layout = values(selection)
        buttons.append({"label": selection, "method": "update", "args": [payload, selected_layout]})
    fig.update_layout(
        title={"text": layout["title.text"], "x": 0.02, "y": 0.97, "yanchor": "top", "font": {"size": 21}},
        height=720, barmode="stack", bargap=0.32, annotations=layout["annotations"],
        legend={"title": {"text": "Booking channel"}, "x": 1.03, "y": 1, "xanchor": "left",
                "itemclick": False, "itemdoubleclick": False},
        updatemenus=[{"type": "buttons", "direction": "right", "x": 0, "y": 1.18,
                      "xanchor": "left", "yanchor": "top", "active": list(selections).index(default_selection),
                      "buttons": buttons}],
        meta={"default_booking_selection": default_selection,
              "denominator": "All retained booking arrivals within each displayed group, including unknown sources"})
    fig.update_xaxes(range=[0, 100], dtick=20, ticksuffix="%", showgrid=True, gridcolor="#E4E8ED")
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=groups, autorange="reversed",
                     tickmode="array", tickvals=groups, ticktext=layout["yaxis.ticktext"])
    return fig, pd.concat(details, names=["Booking selection"])


def _add_booking_channel_figures(d, figures, tables):
    """Compare app/channel use by lot tier and by the existing distance proxy."""
    cohort = _classify_origin_distance(d["cohort"])
    cohort["Booking channel"] = cohort["Source"].map(_booking_channel)
    channels = [channel for channel in BOOKING_CHANNEL_ORDER if cohort["Booking channel"].eq(channel).any()]
    channels = channels or ["Unknown"]
    default = "Rental bookings" if cohort["Occupant group"].eq("Rental").any() else "All included booking types"
    tiers = list(LOT_INVENTORY) + (["Unknown"] if cohort["Category"].eq("Unknown").any() else [])
    tier_note = "Read the four lot tiers separately to compare app use for Bronze, Silver, Gold, and Diamond."
    if not d["tier_metrics_valid"]:
        tier_note += "<br>Source tier labels need review: " + escape(_tier_review_reason(d))
    figures["J_channel_by_tier"], tables["channel_by_tier"] = _channel_comparison_figure(
        cohort, "Category", tiers, channels, "J1. Booking channel by lot tier", {}, tier_note, default)
    threshold = float(DISTANT_MIN_MILES)
    distance_groups = ["Nearby U.S.", "Distant U.S.", "International", "Unknown origin"]
    distance_labels = {"Nearby U.S.": f"U.S. < {threshold:,.0f} miles",
                       "Distant U.S.": f"U.S. >= {threshold:,.0f} miles",
                       "International": "International", "Unknown origin": "Unknown origin"}
    distance_note = (f"Distance uses a state reference point and a {threshold:,.0f}-mile cutoff, not the guest's exact address or driving route."
                     "<br>International origins are separate; U.S. territories are domestic. Unknown origins remain visible.")
    figures["J_channel_by_distance"], tables["channel_by_distance"] = _channel_comparison_figure(
        cohort, "Distance group", distance_groups, channels, "J2. Booking channel by origin distance",
        distance_labels, distance_note, default)
    tables["channel_source_audit"] = cohort.groupby(["Source", "Booking channel", "Occupant group"], dropna=False).size().rename(
        "Booking arrivals").to_frame()
    tables["channel_origin_audit"] = cohort.groupby(
        ["Country code", "Country", "State code", "Distance group", "Booking channel", "Occupant group"], dropna=False).agg(
            **{"Booking arrivals": ("Arrival month", "size"),
               "State-point distance (miles)": ("State-point distance (miles)", "first")})
    d["notes"].append("J1/J2 compare booking_source channels, not owner/rental booking_type. "
        f"Default selection: {default}. Each nonempty bar sums to 100% within its tier or distance group, including unknown sources. "
        "Rentals use the existing verified-label mapping; the All included booking types button also includes owners where present. "
        "Channel colors and patterns are identical in both charts; sample size n counts retained booking/lot-stay rows. "
        "Inspect channel_source_audit.csv before mapping any additional app labels in BOOKING_CHANNEL_ALIASES.")
    if not cohort.empty and not cohort["Booking channel"].eq("App").any():
        d["notes"].append("J1/J2: no booking_source labels were identified as App. Generic online or unmapped labels "
                          "cannot establish whether guests used the app; review channel_source_audit.csv.")
    if "booking_source" not in d["bookings"]:
        d["notes"].append("J1/J2: booking_source is absent, so every channel is Unknown; app use cannot be determined.")


def export_tables(result, output_dir):
    """Save the aggregate CSV tables used to inspect chart calculations."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    for key, table in result["tables"].items():
        table.to_csv(destination / f"{key}.csv", index=True)
    return destination


def _pycharm_renderer_name():
    """Select only an IDE-provided renderer, never Plotly's browser fallback."""
    # PyCharm's sitecustomize installs a PycharmRenderer directly into Plotly's
    # _default_renderers list; it need not appear in the named renderer registry.
    # Inspect both locations, then give the IDE instance an explicit name so
    # figure.show() cannot also invoke a browser or another default renderer.
    candidates = list(getattr(pio.renderers, "_default_renderers", ()))
    candidates.extend(pio.renderers[name] for name in pio.renderers)
    for renderer in candidates:
        renderer_type = type(renderer)
        identity = " ".join((renderer_type.__module__, renderer_type.__name__)).casefold()
        if "pycharm" in identity:
            name = "booking_analytics_pycharm"
            pio.renderers[name] = renderer
            return name
    raise RuntimeError(
        "PyCharm's Plotly backend was not loaded. In PyCharm Settings > Tools > "
        "Python Plots, enable 'Show plots in tool window', then stop and rerun "
        "this file with PyCharm's Run button (not a terminal command). "
        "If it is already enabled, report your PyCharm and Plotly versions. "
        "Set SHOW_CHARTS = False to export only the CSV tables."
    )


def show_charts_in_pycharm(figures):
    """Send all figures to PyCharm and never fall back to an external viewer."""
    if not figures:
        return
    renderer = _pycharm_renderer_name()
    for figure in figures.values():
        figure.show(renderer=renderer)


def main():
    # Preserve leading zeros in identifiers. Numeric calculations parse their own fields.
    data_path = Path(DATA_PATH)
    if not data_path.exists():
        raise FileNotFoundError(f"Bookings CSV not found: {data_path.resolve()}. Set DATA_PATH near the top of this script.")
    raw = pd.read_csv(data_path, dtype="string")
    result = build_analytics(raw, start=EXTRA_START, end=EXTRA_END, as_of=AS_OF_DATE,
        booking_types=EXTRA_RENTAL_BOOKING_TYPES, lot_categories=LOT_CATEGORIES,
        guest_id_col=GUEST_ID_COLUMN, status_column=STATUS_COLUMN, included_statuses=INCLUDED_STATUSES)
    export_tables(result, OUTPUT_DIR)
    if SHOW_CHARTS:
        show_charts_in_pycharm(result["figures"])
    return result


if __name__ == "__main__":
    main()
