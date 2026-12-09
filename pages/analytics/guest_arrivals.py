import streamlit as st
import os
import json
import glob
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import us
from data_loader import load_data, load_calendar, load_bookings, RENTER

df = load_data()
cal = load_calendar()
r = df[df["booking_type"] == RENTER]

st.header("Guest Arrivals")
st.write("Analyze when guests arrive throughout the year, highlighting monthly and seasonal travel patterns. " \
"Explore peak arrival periods, fluctuations in guest activity, "
"and trends that may help inform resource allocation.") # resource allocation? ways they can potential attract more people?

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

st.subheader("Figure 1: Booking lead time by arrival month")
with st.container(border=True):
    st.markdown("**How to Read This Chart:** Each box shows how far in advance guests"
        " booked stays that began in the month. The line inside the box is the median. "
        "Individual dots show bookings made unusually far in advance."
        "\n\n**Keep In Mind:** The month on the chart is the check in month. A stay"
        " booked in December for a March stay appears under March."
                )


# region CSV setup for 2025
bookings = load_bookings()
month_names = pd.date_range("2025-01-01", periods=12, freq="MS").strftime("%B").tolist()
arrivals = bookings.loc[bookings["start_date"].dt.year.eq(2025)].copy()

# D: Booking lead time by arrival month.
# Missing or negative lead times are excluded from this graph only.
arrivals["Lead time (days)"] = (arrivals["start_date"] - arrivals["booked_at"]).dt.days
lead = arrivals.loc[arrivals["Lead time (days)"].ge(0)].copy()
lead["Arrival month"] = lead["start_date"].dt.month_name()
if lead.empty:
    st.info("No valid booking lead times. Check booked_at in the CSV.")
else:
    fig = px.box(
        lead,
        x="Arrival month",
        y="Lead time (days)",
        points="outliers",
        category_orders={"Arrival month": month_names},
        custom_data=["Arrival month", "booked_at", "start_date"],
    )

    fig.update_xaxes(
        title_text="Check-in month (2025)",
        type="category",
        tickmode="array",
        tickvals=month_names,
        categoryorder="array",
        categoryarray=month_names,
        range=[-0.5, 11.5],
        tickangle=-45,
    )

    fig.update_yaxes(
        title_text="Days between booking and check-in",
        showgrid=True,
        gridcolor="#64748B",
        gridwidth=1.5,
        zeroline=True,
        zerolinecolor="#94A3B8",
        zerolinewidth=2,
    )

    fig.update_traces(
        name="Booking lead time (days)",
        hoverlabel_namelength=0,
        line_width=3,
        hoveron="boxes+points",
        yhoverformat="$,.2~f",
        hovertemplate=(
            "<b>Individual booking · Outlier for %{customdata[0]}</b><br>"
            "Booked <b>%{y:,.0f} days</b> before check-in<br>"
            "Booking date: %{customdata[1]|%b %d, %Y}<br>"
            "Check-in date: %{customdata[2]|%b %d, %Y}"
            "<extra></extra>"
        ),
    )

    fig.update_layout(
        hovermode="closest",
        hoverlabel=dict(
            align="left",
            bgcolor="#182433",
            bordercolor="#94A3B8",
            font=dict(color="#F1F5F9", size=14),
        ),
    )

    st.plotly_chart(
        fig,
        width="stretch",
        key="lead_time_d",
        config={
            "locale": "en-US",
            "locales": {
                "en-US": {
                    "format": {"currency": ["", " days"]},
                    "dictionary": {
                        "q1:": "First quartile (25th percentile):",
                        "q3:": "Third quartile (75th percentile):",
                    }
                }
            },
        },
    )
# End of this

with st.container(border=True):
    st.markdown("**What It Shows:** "
                "Across every month, the median booking lead"
                " time was under two months. The greatest median"
                " booking times were in September and October with"
                " about six weeks, while September had the widest range"
                " among the middle half of bookings.\n\n"
                "**Unusual Activity:** Some guests decided to book a year or more "
                "in advance, with one guest in October deciding to book 2.7 years in advance."
                )



# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

# region Graph2: When do guests arrive during the year?
# Data: r (renter bookings), cal (2025 calendar with us_holiday / lv_event / resort_event)
# Output: light gray line = daily check-ins; blue line = 7-day moving average;
#         yellow triangles (top) = US holidays; solid orange bands = Las Vegas events;
#         striped purple bands = resort events
# Colors follow the Okabe-Ito colorblind-safe palette. Each overlay type also has a
# different shape (triangle / solid band / striped band), so it never relies on color alone.
# All five are labeled in the chart's own legend, so the legend always matches the chart.

# ---- Colors: defined once here so the chart and the text always match ----
COLOR_DAILY = "rgba(197, 202, 211, 0.75)"   # light gray, slightly transparent
COLOR_AVG = "#56B4E9"                       # sky blue
COLOR_HOLIDAY = "#F0E442"                   # yellow
COLOR_LV = "rgba(230, 159, 0, 0.4)"         # orange at 40% opacity
COLOR_RESORT = "#CC79A7"                    # reddish purple (stripes)
COLOR_RESORT_BG = "rgba(204, 121, 167, 0.25)"  # light purple behind the stripes

# Plain-language title lives in the dashboard, not inside the chart
st.subheader("Figure 2: Daily renter check-ins with U.S. holidays and events, 2025")

# ---- Text BEFORE the chart: what the chart is for + how to use it ----
# Lines and overlays are not described here: the chart legend already labels them.
# A bordered container keeps text in the default white color (st.info forces blue text)
with st.container(border=True):
    st.markdown(
        "**How To Read This Chart:** Each point is the number of guests who "
        "checked in on that day in 2025. Follow the **blue 7-day average** to see "
        "the seasonal pattern, then check whether it rises near the **holidays and "
        "events** marked on the chart. Hover over any day for details, and use "
        "**Show on chart** to turn markers on or off."
    )
    st.markdown(
        "**Keep In Mind:** This chart **counts arrivals, not how full the resort is**. "
        "A guest who stays for months is **counted only once**, on the day they arrive."
    )

# ---- Filters: let viewers choose which overlays to show ----
OVERLAYS = ["US holidays", "Las Vegas events", "Resort events"]
st.markdown("**Show on chart:**")
cols = st.columns([1, 1, 1, 3])   # 3 narrow columns + empty space, keeps the boxes close together
shown = [
    o for o, col in zip(OVERLAYS, cols)
    if col.checkbox(o, value=True, key=f"g1_{o}")
]

# ---- Data prep ----
# Count check-ins per day
daily = r["start_date"].value_counts()
cal["checkins"] = cal["date"].map(daily).fillna(0).astype(int)

# 7-day moving average to smooth daily noise and make the trend clearer
cal["avg7"] = cal["checkins"].rolling(7, center=True, min_periods=1).mean().round(1)

# Combine LV event and resort event names into hover text (blank if none)
ev = cal["lv_event"].map(lambda x: f"<br>Event: {x}" if pd.notna(x) else "")
res = cal["resort_event"].map(lambda x: f"<br>Resort event: {x}" if pd.notna(x) else "")
cal["note"] = ev + res

# Fixed y-axis: extra headroom at the top so the holiday triangles sit above the data
data_max = cal["checkins"].max()
tri_y = data_max * 1.08      # height of the triangle row
y_max = data_max * 1.15      # top of the y-axis

# Each event day is drawn as a band from 12 hours before to 12 hours after (one full day)
half = pd.Timedelta(hours=12)

fig = go.Figure()

def add_bands(dates, name, fillcolor, pattern=None, rank=None):
    """Draw one-day background bands as a single filled trace.
    `pattern` adds stripes, so resort events differ from LV events by shape, not just color.
    `rank` sets the item's position in the legend."""
    xs, ys = [], []
    for d in dates:
        # Rectangle corners, then None to start the next rectangle
        xs += [d - half, d + half, d + half, d - half, d - half, None]
        ys += [0, 0, y_max, y_max, 0, None]
    fig.add_scatter(x=xs, y=ys, mode="lines", fill="toself", fillcolor=fillcolor,
                    fillpattern=pattern, line_width=0, name=name,
                    hoverinfo="skip", showlegend=True, legendrank=rank)


# ---- Layer 1 (bottom): event bands, added first so they sit behind the lines ----
if "Las Vegas events" in shown:
    add_bands(cal["date"][cal["lv_event"].notna()], "Las Vegas event", COLOR_LV, rank=4)

if "Resort events" in shown:
    add_bands(cal["date"][cal["resort_event"].notna()], "Resort event", COLOR_RESORT_BG,
              pattern=dict(shape="/", fgcolor=COLOR_RESORT, bgcolor=COLOR_RESORT_BG,
                           size=8, solidity=0.4),
              rank=5)

# ---- Layer 2: data lines ----
# Both lines show the same full info, so whichever line you hover, you see the whole day
fig.add_scatter(
    x=cal["date"], y=cal["checkins"], name="Daily check-ins",
    line=dict(color=COLOR_DAILY, width=1.2),
    customdata=cal[["avg7", "note"]],
    hovertemplate="%{x|%a, %b %d}<br>Check-ins: %{y}"
                  "<br>7-day average: %{customdata[0]}%{customdata[1]}<extra></extra>",
    legendrank=1,
)
fig.add_scatter(
    x=cal["date"], y=cal["avg7"], name="7-day average",
    line=dict(color=COLOR_AVG, width=3),
    customdata=cal[["checkins", "note"]],
    hovertemplate="%{x|%a, %b %d}<br>Check-ins: %{customdata[0]}"
                  "<br>7-day average: %{y}%{customdata[1]}<extra></extra>",
    legendrank=2,
)

# ---- Layer 3 (top): holiday triangles in a row above the data ----
if "US holidays" in shown:
    hol_mask = cal["us_holiday"].notna()
    hol_dates = cal.loc[hol_mask, "date"]
    fig.add_scatter(
        x=hol_dates, y=[tri_y] * hol_mask.sum(), mode="markers",
        marker=dict(symbol="triangle-down", size=12, color=COLOR_HOLIDAY),
        name="US holiday", showlegend=True, legendrank=3,
        text=cal.loc[hol_mask, "us_holiday"],                         # holiday name per triangle
        hovertemplate="%{x|%a, %b %d}<br>Holiday: %{text}<extra></extra>",
    )

# ---- Layout ----
fig.update_layout(
    hovermode="closest",   # show only what's directly under the cursor
    xaxis_title=None, yaxis_title="Check-ins per day",
    yaxis_range=[0, y_max],
    xaxis_range=["2024-12-27", "2026-01-05"],
    # Legend explains only; clicking it does nothing, so the pills stay the one on/off control
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0,
                itemclick=False, itemdoubleclick=False),
    margin=dict(t=40),
)
# Dashed guide line drawn from the hovered point across the full chart height
fig.update_xaxes(showspikes=True, spikemode="across", spikesnap="data",
                 spikedash="dash", spikecolor=COLOR_HOLIDAY, spikethickness=1.5)

st.plotly_chart(fig, width="stretch")

# Text: What it shows
with st.container(border=True):
    st.markdown(
        "**What It Shows:** Check-ins **peak in October** and are **lowest in January "
        "and from mid-July through August**. The summer dip may be linked to the "
        "**Las Vegas heat**. The **busiest single day falls around LVM PBR Rodeo "
        "Weekend**. Some fall arrivals may be guests settling in for the **winter "
        "season**, but this chart alone can't confirm why.\n\n"
        "**Holidays don't have a consistent effect.** Check-ins **rise just before "
        "Presidents' Day and July 4**, while **Memorial Day and Labor Day show little "
        "change**. Other short spikes may come from **group bookings or local events**."
    )
# endregion

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

# region Graph3: Renter check-ins by day of week and length of stay, 2025
# Data: r (renter bookings: start_date, trip_nights)
# Output: stacked bars of check-ins by weekday — solid = short stays, striped = long stays
#         (one color; stay type is shown by fill pattern, not by color);
#         the two busiest days are bright, other days dimmed; total check-ins above each bar;
#         long-stay share under each day name; annotations for busiest and quietest days;
#         collapsible data table below

# ---- Settings: change here, and the chart, text, and table all update together ----
LONG_STAY_NIGHTS = 21        # 21+ nights = long stay (project definition; matches "stay 21 pay 18" promo tier)
COLOR_BAR = "#2EC4A0"        # teal green; contrast vs dark background #0E1117 = 8.6:1 (WebAIM)
COLOR_STRIPE = "#FAFAFA"     # near-white stripes on the long-stay section (visible on the dark page)
DIM_OPACITY = 0.55           # dimmed bars still reach 3.3:1 contrast (WCAG minimum for graphics is 3:1)
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]

# Academic-style section title describing what the chart shows
st.subheader("Figure 3: Renter check-ins by day of week and length of stay, 2025")

# ---- Text BEFORE the chart: what the chart is for + how to use it ----
# A bordered container keeps text in the default white color (st.info forces blue text)
with st.container(border=True):
    st.markdown(
        "**How To Read This Chart:** The taller the bar, the more guests checked in "
        "on that day of the week. The **striped top section** of each bar is guests who "
        f"stayed **{LONG_STAY_NIGHTS} nights or more**. The **percentage under each day "
        "name** is the share of that day's check-ins made up by these long-stay guests."
    )
    st.markdown(
        "**Keep In Mind:** Guests are counted by **arrival day**, and each guest is "
        "**counted only once**. For example, a guest who arrives on a Friday and stays "
        "three months is counted only in the Friday bar. So the tallest bar is the day "
        "with the **most arrivals**; the day the resort is actually fullest may be a "
        "different one."
    )

# ---- Data prep ----
# Label each booking with its check-in weekday and stay type
dow = r.assign(
    day=r["start_date"].dt.day_name(),
    stay=r["trip_nights"].ge(LONG_STAY_NIGHTS).map({True: "Long stay", False: "Short stay"}),
)

# Count bookings per weekday x stay type, in Monday-to-Sunday order
# (reindex fills 0 if a day or stay type happens to have no bookings)
counts = (pd.crosstab(dow["day"], dow["stay"])
          .reindex(index=DAY_ORDER, columns=["Short stay", "Long stay"], fill_value=0))
counts["Total"] = counts["Short stay"] + counts["Long stay"]
counts["Pct long"] = counts["Long stay"] / counts["Total"]          # long stays that day / all check-ins that day
counts["Pct of year"] = counts["Total"] / counts["Total"].sum()     # this day's check-ins / all check-ins in the year (bracket + table only)

# Busiest two days and quietest day come from the data (not hard-coded),
# sorted Monday-to-Sunday so the text reads naturally ("Thursday and Friday")
top2 = sorted(counts["Total"].nlargest(2).index, key=DAY_ORDER.index)
quiet = counts["Total"].idxmin()
busy_share = counts.loc[top2, "Total"].sum() / counts["Total"].sum()

# Overall long-stay share across the whole year
long_share = counts["Long stay"].sum() / counts["Total"].sum()

# Busiest days bright, other days dimmed
opacity = [1 if d in top2 else DIM_OPACITY for d in DAY_ORDER]

# ---- Chart ----
fig = go.Figure()

# Short stays first, so they sit at the bottom of each stacked bar — solid fill
fig.add_bar(
    x=DAY_ORDER, y=counts["Short stay"], name=f"Short stay (under {LONG_STAY_NIGHTS} nights)",
    marker=dict(color=COLOR_BAR, opacity=opacity),
    hovertemplate="%{x}<br>Short stays: %{y}<extra></extra>",
)
# Long stays on top — same teal base with light stripes, so the difference is shape, not color.
# bgcolor must be set explicitly: by default Plotly makes the pattern background transparent,
# which would let the black page show through.
# Stripes are light (not black) so they stay visible on the dark background.
fig.add_bar(
    x=DAY_ORDER, y=counts["Long stay"], name=f"Long stay ({LONG_STAY_NIGHTS}+ nights)",
    marker=dict(color=COLOR_BAR, opacity=opacity,
                pattern=dict(shape="/", bgcolor=COLOR_BAR, fgcolor=COLOR_STRIPE,
                             size=6, solidity=0.5)),
    customdata=counts["Pct long"],
    hovertemplate="%{x}<br>Long stays: %{y} (%{customdata:.0%} of that day)<extra></extra>",
)

# Total check-ins above each bar (an invisible text-only trace).
# Only one percentage per bar on the chart: the long-stay share under each day name.
fig.add_scatter(
    x=DAY_ORDER, y=counts["Total"], mode="text",
    text=[f"<b>{t}</b>" for t in counts["Total"]],
    textposition="top center", textfont=dict(color="#FAFAFA"),
    showlegend=False, hoverinfo="skip",
)

# ---- Annotations ----
top_y = counts["Total"].max()

# Bracket over the busiest two days. On a category axis, bars sit at positions 0..6,
# so each bar spans roughly ±0.4 around its position.
# Note: this assumes the two busiest days are next to each other (e.g., Thu + Fri).
i1, i2 = DAY_ORDER.index(top2[0]), DAY_ORDER.index(top2[1])
bracket_y = top_y * 1.15
fig.add_shape(type="path",
              path=f"M {i1 - 0.4},{bracket_y * 0.97} L {i1 - 0.4},{bracket_y} "
                   f"L {i2 + 0.4},{bracket_y} L {i2 + 0.4},{bracket_y * 0.97}",
              line=dict(color="#FAFAFA", width=1.2))
fig.add_annotation(x=(i1 + i2) / 2, y=bracket_y, yshift=12, showarrow=False,
                   text=f"Busiest: {top2[0][:3]} + {top2[1][:3]} = {busy_share:.0%} of check-ins",
                   font=dict(color="#FAFAFA", size=13))

# "Quietest" label above the lowest bar (above its total label)
fig.add_annotation(x=quiet, y=counts.loc[quiet, "Total"], yshift=30, showarrow=False,
                   text="Quietest", font=dict(color="#C5CAD3", size=12))

# Long-stay share under each day name, since the striped sections are too thin to hold text
tick_text = [
    f"{d}<br><span style='font-size:12px;color:#C5CAD3'>{p:.0%} long stay</span>"
    for d, p in zip(DAY_ORDER, counts["Pct long"])
]
fig.update_xaxes(tickvals=DAY_ORDER, ticktext=tick_text)

# ---- Layout ----
fig.update_layout(
    barmode="stack",
    bargap=0.25,
    xaxis_title=None,
    # Numbers are labeled on the bars, so the y-axis, gridlines, and ticks aren't needed
    yaxis=dict(visible=False, range=[0, top_y * 1.3]),  # headroom for labels and bracket
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0,
                traceorder="normal"),  # same order as the stack: short stay first
    margin=dict(t=40),
)
st.plotly_chart(fig, width="stretch")

# ---- Text AFTER the chart: What it shows ----
# Numbers are computed from the data, so the text always matches the chart
with st.container(border=True):
    st.markdown(
        f"**What It Shows:** **Most guests arrive on {top2[0]} and {top2[1]}**, which "
        f"together account for about **{busy_share:.0%} of the year's check-ins**. "
        f"**{quiet} has the fewest**, with only **{counts.loc[quiet, 'Total']} arrivals**. "
        "Arrivals on the other days are fairly similar.\n\n"
        f"**Long-stay guests ({LONG_STAY_NIGHTS}+ nights) make up only a small share of "
        f"arrivals on every day**, about **{long_share:.0%} for the year overall**. So the "
        "differences between weekdays come mainly from **short-stay guests**. Although "
        f"**{top2[0]}** is one of the two busiest arrival days, its long-stay share is "
        "**among the lowest of the week**."
    )

# ---- Collapsible data table ----
with st.expander("View data table"):
    # Column guide above the table. The worked example uses the busiest day and is
    # computed from the data, so the numbers always match the table below.
    ex = top2[0]
    ex_long, ex_total = counts.loc[ex, "Long stay"], counts.loc[ex, "Total"]
    year_total = counts["Total"].sum()
    st.markdown(
        "- **Total** — all check-ins on that day; equals Short stay + Long stay\n"
        f"- **Short stay** — guests who stayed fewer than {LONG_STAY_NIGHTS} nights\n"
        f"- **Long stay** — guests who stayed {LONG_STAY_NIGHTS} nights or more\n"
        "- **Long-stay share of the day** — the share of that day's guests who are "
        "long-stay guests.  \n"
        "  Calculated as that day's Long stay ÷ that day's Total "
        f"(e.g., {ex}: {ex_long} ÷ {ex_total} ≈ {ex_long / ex_total:.0%})\n"
        "- **Share of all check-ins** — that day's check-ins as a share of all "
        "check-ins in the year.  \n"
        "  Calculated as that day's Total ÷ the sum of Total across all 7 days, "
        f"{year_total:,} (e.g., {ex}: {ex_total} ÷ {year_total:,} ≈ {ex_total / year_total:.0%})"
    )
    table = pd.DataFrame({
        "Day": DAY_ORDER,
        "Total": counts["Total"].values,
        "Short stay": counts["Short stay"].values,
        "Long stay": counts["Long stay"].values,
        "Long-stay share of the day": counts["Pct long"].map("{:.0%}".format).values,
        "Share of all check-ins": counts["Pct of year"].map("{:.0%}".format).values,
    })
    st.dataframe(table, hide_index=True, width="stretch")
# endregion

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

# region Graph4: Monthly guest origins map (US states + Canadian provinces)
# Data: df (all bookings: guest_address_state, start_date);
#       GeoJSON boundary files for US states and Canadian provinces
# Output: animated choropleth map, one frame per month; darker = more guests
#         from that state/province; Nevada outlined in red as the resort's home state
# the geo.json files containing US & CAN

st.subheader("Figure 4: Monthly distribution of North American guests")

with st.container(border=True):
    st.write("""
    **How to Read This Chart:** This interactive choropleth map illustrates the monthly distribution
    of guests traveling from the United States and Canada to the resort. Use the play
    and pause controls beneath the map to animate guest origins from
    January through December, or select an individual month using the
    slider. This allows you to identify seasonal trends, peak travel
    months, and changes in geographic guest distribution throughout
    the year.
    """)

    st.markdown("**Things to Keep In Mind:**")
    st.markdown("""
    - **Color Intensity:** Darker colors represent states or provinces
      with higher guest counts, while lighter colors indicate fewer guests.
    - **Nevada:** Nevada is outlined in red to highlight the location
      of the resort.
    - **California's Influence:** California accounts for a substantial
      portion of the guest population, which may dominate the color scale
      and make differences between other states and provinces less noticeable.
    """)

US_FOLDER = "us_states"
CANADA_FOLDER = "canadian_providences"

all_features = []

# read us files
nv_feature = None

us_files = glob.glob(os.path.join(US_FOLDER, "*.json")) + glob.glob(os.path.join(US_FOLDER, "*.geojson"))
for file_path in us_files:
    # get 2 letter abbreviation based on code (California --> CA)
    filename = os.path.basename(file_path)
    state_code = filename.split(".")[0].upper()  # Extracts 'AK'

    with open(file_path, "r") as f:
        data = json.load(f)

        if "features" in data and len(data["features"]) > 0:
            feature = data["features"][0]
        else:
            feature = data if data.get("type") == "Feature" else {"type": "Feature", "geometry": data}

        # standardize the property map key to the 2-letter code
        feature.setdefault("properties", {})
        feature["properties"]["postal_id"] = state_code
        all_features.append(feature)

        if state_code == "NV":
            nv_feature = feature
nv_geojson = {"type": "FeatureCollection", "features": [nv_feature]} if nv_feature else None

# read can file
canada_files = glob.glob(os.path.join(CANADA_FOLDER, "*canada_provinces*.json")) + glob.glob(
    os.path.join(CANADA_FOLDER, "*canada_provinces*.geojson"))
if canada_files:
    with open(canada_files[0], "r") as f:
        data = json.load(f)
        features = data.get("features", [])

        # dictionary mapping full Canadian names to 2-letter codes
        canada_postal_map = {
            "Ontario": "ON", "Quebec": "QC", "Nova Scotia": "NS", "New Brunswick": "NB",
            "Manitoba": "MB", "British Columbia": "BC", "Prince Edward Island": "PE",
            "Saskatchewan": "SK", "Alberta": "AB", "Newfoundland and Labrador": "NL"
        }

        for feature in features:
            geo_name = feature.get("properties", {}).get("name", "")
            feature["properties"]["postal_id"] = canada_postal_map.get(geo_name, geo_name)
            all_features.append(feature)

# combine into a unified master collection
combined_geojson = {"type": "FeatureCollection", "features": all_features}

df = pd.read_csv('motorcoachdata_new.csv')

df['start_date'] = pd.to_datetime(df['start_date'], format='%m/%d/%Y') # specify current formating in dataset
df['start_month'] = pd.to_datetime(df['start_date']).dt.strftime('%B') # counting the specific months of starting

# group by state and month
monthly_counts = df.groupby(['guest_address_state', 'start_month']).size().reset_index(name='guest_count')

# Dictionary of full US state names
us_state_names = {
    state.abbr: state.name
    for state in us.states.STATES
}

# Dictionary of Canadian province names
canada_province_names = {
    "AB": "Alberta",
    "BC": "British Columbia",
    "MB": "Manitoba",
    "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador",
    "NS": "Nova Scotia",
    "NT": "Northwest Territories",
    "NU": "Nunavut",
    "ON": "Ontario",
    "PE": "Prince Edward Island",
    "QC": "Quebec",
    "SK": "Saskatchewan",
    "YT": "Yukon"
}

# Combine both dictionaries
region_names = {**us_state_names, **canada_province_names}

# Create a new column containing full state/province names
monthly_counts["region_full_name"] = (
    monthly_counts["guest_address_state"]
    .map(region_names)
    .fillna(monthly_counts["guest_address_state"])
)

month_order = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
monthly_counts['start_month'] = pd.Categorical(monthly_counts['start_month'], categories=month_order, ordered=True)
monthly_counts = monthly_counts.sort_values('start_month')

max_guests = monthly_counts['guest_count'].max()

# choropleth map
fig_distribution = px.choropleth(
    monthly_counts,
    geojson=combined_geojson,
    locations="guest_address_state",
    featureidkey="properties.postal_id",
    color="guest_count",
    animation_frame="start_month",
    range_color=[0, max_guests],
    scope="north america",
    color_continuous_scale="oranges",

    # Pass full names and month into hover data
    custom_data=["region_full_name", "start_month"],

    labels={
        "start_month": "Month",
        "guest_count": "Number of Guests",
        "guest_address_state": "Guest State/Province"
    }
)

# Customize hover block
hover_template = (
    "Month: %{customdata[1]}<br>"
    "Guest State/Province: %{customdata[0]}<br>"
    "Number of Guests: %{z}"
    "<extra></extra>"
)

# Apply to the initial map
fig_distribution.update_traces(
    hovertemplate=hover_template
)

# Apply to every frame
for frame in fig_distribution.frames:
    for trace in frame.data:
        trace.hovertemplate = hover_template

fig_distribution.update_geos(
    visible=True,
    scope="north america",
    projection_type="mercator",
    center=dict(lat=45, lon=-105),
    lataxis_range=[15, 75],
    lonaxis_range=[-170, -50],
    showland=True,
    landcolor="lightgray",
    showcountries=True,
    countrycolor="black",
    showcoastlines=True,
    coastlinecolor="black"
)

# Style state/province boundaries
fig_distribution.update_traces(
    marker_line_color="black",
    marker_line_width=0.8
)

# Configure layout
fig_distribution.update_layout(
    height=700,
    margin=dict(l=0, r=0, t=60, b=0),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="white")
)

fig_distribution.update_geos(
    bgcolor="rgba(0,0,0,0)",
    showocean=False,
    showland=True,
    landcolor="#262730",
    showlakes=False,
    showcountries=True,
    countrycolor="#888888",
    showcoastlines=True,
    coastlinecolor="#888888"
)

fig_distribution.layout.sliders[0].currentvalue.prefix = "Month: "

if nv_geojson:
    nv_border_map = px.choropleth(
        data_frame={"state": ["NV"]}, 
        geojson=nv_geojson,
        locations="state",
        featureidkey="properties.postal_id",
        color_discrete_sequence=["rgba(0,0,0,0)"] 
    )

    nv_border_map.update_traces(
        marker_line_width=4,        # Thick border width
        marker_line_color="red", # Stark outline color
        hoverinfo="skip",            # Keeps the thick line from triggering duplicate tooltips
        hovertemplate=None
    )

    # layer the permanent border directly on top of main map
    fig_distribution.add_traces(nv_border_map.data)

st.plotly_chart(
    fig_distribution,
    width="stretch"
)

with st.container(border=True):
    st.write("""
        **Key Findings & Insights:** October is the peak month for 
        guest activity at Las Vegas Motorcoach Resort, with the highest 
        concentration of visitors originating from the United States and Canada. 
        This seasonal increase coincides with the resort's annual Welcome Back Weekend, 
        a major event for owners and renters that may contribute to increased resort traffic.

        Within the United States, California contributes the largest number 
        of guests during October, followed by Nevada and Texas. In contrast, 
        June and July experience relatively lower guest activity, potentially 
        reflecting the impact of Las Vegas's extreme summer temperatures on 
        rental activity travel and rental demand.

        Overall, the visualization highlights a clear seasonal pattern,
        with October representing the strongest period of guest activity 
        across the resort's two largest markets: the United States and Canada.
        """)
# endregion

# region Market Advice
st.subheader("Market advice")

with st.container(border=True):
    st.markdown(
        "The advice below is based on 2025 booking data. It reflects the "
        "**number of bookings**, not revenue or profit.\n\n"

        "**1. Feature events that drive check-in spikes in advertising and on the "
        "Activities page.**  \n"
        "Check-ins rose noticeably around **Welcome Back Weekend and the PBR Rodeo in "
        "October** (see Figure 2). Highlighting these events may help attract more guests.\n\n"

        "**2. Focus holiday promotions on Presidents' Day and July 4.**  \n"
        "Holidays don't have a consistent effect on check-ins, so promotions may not be "
        "needed for every holiday. Check-ins rose noticeably in the days before "
        "**Presidents' Day and July 4** (see Figure 2).\n\n"

        "**3. Use targeted promotions during slow periods.**  \n"
        "**January and mid-July through August** had the fewest check-ins of the year "
        "(see Figure 2), and the summer dip may be linked to the Las Vegas heat. Options "
        "include **summer discounts** or outreach to **nearby guests who are less affected "
        "by the heat**.\n\n"

        "**4. Launch ads about 1–2 months before the check-in month.**  \n"
        "The median booking lead time was under two months in every month (see Figure 1). "
        "**September and October had the longest lead times, about six weeks**, so fall "
        "campaigns could start earlier."
    )
# endregion