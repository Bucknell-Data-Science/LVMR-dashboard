import streamlit as st
import os
import json
import glob
import pandas as pd
import us
from pathlib import Path
import plotly.graph_objects as go
import plotly.express as px
import country_converter as coco

from data_loader import load_data, RENTER, load_bookings, COLD, load_calendar
df = load_data()
r = df[df["booking_type"] == RENTER]

st.header("Guest Origins")
st.write("Explore the geographic origins of guests traveling to the resort, " \
"including the states, provinces, and regions they travel from. " \
"Identify key visitor markets, compare geographic trends, and examine how guest origins change throughout the year.")

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

# region Graph1: Stay length distribution by guest origin, 2025
# Data: r (renter bookings with trip_nights and origin_group); COLD (set of cold-winter state codes)
# Output: grouped histogram of nights per booking, as % of each origin group's bookings;
#         solid bars = Warm/Nearby US, striped = Cold US, dotted = Canada;
#         dashed line at the long-stay cutoff; yellow labels at promo tiers (7/14/30);
#         origin group definitions above the chart; collapsible data table below

# ---- Settings ----
LONG_STAY_NIGHTS = 21        # same long-stay definition as Graph 2
PROMO_TIERS = [7, 14, 30]    # 2025 free-night promotion tiers
ORIGIN_ORDER = ["Warm/Nearby US", "Cold US", "Canada"]
# Colors not used in the other figures; warm color = Warm US, cool color = Cold US.
# Contrast vs dark background #0E1117 (WebAIM formula): 8.2:1, 7.9:1, 11.5:1 (graphics need 3:1).
# Patterns make the groups distinguishable even without color.
ORIGIN_COLOR = {"Warm/Nearby US": "#FF8A65",   # coral
                "Cold US": "#B39DDB",          # lavender
                "Canada": "#A6D96A"}           # light green
ORIGIN_PATTERN = {"Warm/Nearby US": "", "Cold US": "/", "Canada": "."}   # solid / stripes / dots
ORIGIN_TINT = {"Cold US": "rgba(179, 157, 219, 0.25)",                   # light fill behind
               "Canada": "rgba(166, 217, 106, 0.25)"}                    # the stripes / dots

# ---- Data prep (done first, because the text below uses these numbers) ----
# Only the three origin groups; guests from other countries are excluded
plot_data = r[r["origin_group"] != "Other"].copy()
other_n = (r["origin_group"] == "Other").sum()

# Summary per group: bookings, median nights, number and share of long stays
summary = (plot_data.groupby("origin_group")
           .agg(bookings=("trip_nights", "size"),
                median_nights=("trip_nights", "median"),
                long_stays=("trip_nights", lambda s: (s >= LONG_STAY_NIGHTS).sum()))
           .reindex(ORIGIN_ORDER))
summary["long_stay_pct"] = summary["long_stays"] / summary["bookings"]

# Academic-style section title
st.subheader("Figure 1: Stay length distribution by guest origin, 2025")

# ---- Text BEFORE the chart: group definitions + how to read ----
# Pattern-to-group mapping, the dashed line, and the axis meaning are not repeated here:
# the legend and the chart labels already show them.
tiers_text = ", ".join(str(n) for n in PROMO_TIERS[:-1]) + f", and {PROMO_TIERS[-1]}"
with st.container(border=True):
    # Definitions come first, so readers know who is in each group before reading the bars.
    # Built from COLD, so they update automatically if the list changes.
    st.markdown(
        "**Guest Origin Groups:** Bookings are split into three groups based on the "
        "guest's home address:\n"
        f"- **Cold US** (US states with colder winters): {', '.join(sorted(COLD))}\n"
        "- **Warm/Nearby US** (all other US states)\n"
        "- **Canada** (guests with a Canadian address)\n\n"
        f"Only these three groups are shown. The {other_n} bookings from other countries "
        "are not included."
    )
    st.markdown(
        "**How To Read This Chart:** Bar height shows, **out of all bookings in that group, "
        "the share that lasted that many nights**. Each group adds up to 100%, so even though "
        "the groups have different numbers of bookings, you can directly compare **which "
        f"group stays longer more often**. The **yellow labels at {tiers_text} nights** above "
        "the chart mark the resort's 2025 free-night promotion tiers."
    )

# ---- Chart ----
fig = px.histogram(
    plot_data, x="trip_nights", color="origin_group",
    pattern_shape="origin_group",            # a different fill pattern per group
    histnorm="percent", barmode="group",
    color_discrete_map=ORIGIN_COLOR,
    pattern_shape_map=ORIGIN_PATTERN,
    category_orders={"origin_group": ORIGIN_ORDER},
    labels={"trip_nights": "Nights per booking", "origin_group": "Guest origin"},  # readable hover labels
)

# One bar per night: bins of width 1 from 0 to 35 (a 7-night stay falls in the 7–8 bin)
fig.update_traces(xbins=dict(start=0, end=35, size=1))

# Patterned groups: strong-colored stripes/dots on a light tint, with a colored outline,
# so the thin bars stay visible on the dark background
for name, tint in ORIGIN_TINT.items():
    color = ORIGIN_COLOR[name]
    fig.update_traces(
        selector=dict(name=name),
        marker_pattern=dict(fillmode="replace", fgcolor=color, bgcolor=tint, size=5, solidity=0.5),
        marker_line=dict(color=color, width=0.8),
    )
# Hover box: group name only, rounded percentage, plain-language wording
fig.for_each_trace(lambda t: t.update(
    hovertemplate=(
        f"<b>{t.name}</b><br>"
        "%{x} nights<br>"
        f"%{{y:.1f}}% of {t.name} bookings"
        "<extra></extra>"
    )
))

# Long-stay cutoff
fig.add_vline(x=LONG_STAY_NIGHTS, line_dash="dash", line_color="#C5CAD3",
              annotation_text=f"{LONG_STAY_NIGHTS} nights (long stay)",
              annotation_position="top right", annotation_font_color="#E6E6E6")

# Promo tier labels above the chart. x = n + 0.5 is the center of the n-night bin.
for n in PROMO_TIERS:
    fig.add_annotation(x=n + 0.5, y=1, yref="paper", yanchor="bottom", showarrow=False,
                       text=f"{n} nights<br>▼", font=dict(color="#F0E442", size=12))

fig.update_xaxes(range=[0, 35], dtick=5)
fig.update_layout(
    yaxis_title="% of the group's bookings with this many nights",
    legend=dict(title=None, orientation="h", yanchor="bottom", y=1.15, x=0),  # above the promo labels
    margin=dict(t=90),       # room for the legend and promo labels
)
st.plotly_chart(fig, use_container_width=True)

# ---- Text AFTER the chart: What it shows ----
# Medians and long-stay shares come from the summary table, so text and table always match
med = summary["median_nights"]
pct = summary["long_stay_pct"]
with st.container(border=True):
    st.markdown(
        "**What It Shows:** **All three groups mostly book stays of less than a week.** "
        f"The median stay is **{med['Warm/Nearby US']:g} nights for Warm/Nearby US**, "
        f"**{med['Cold US']:g} for Cold US**, and **{med['Canada']:g} for Canada**.\n\n"
        f"The **long-stay share ({LONG_STAY_NIGHTS}+ nights)** is **{pct['Canada']:.1%} for "
        f"Canadian** and **{pct['Cold US']:.1%} for Cold US** guests, **about twice** that of "
        f"**Warm/Nearby US ({pct['Warm/Nearby US']:.1%})**. This fits the pattern of guests "
        "from colder places spending long periods somewhere warmer in winter "
        "(**snowbird travel**). Whether these long stays cluster in winter would need to be "
        "checked against check-in months.\n\n"
        f"Bookings also **peak at {tiers_text} nights**, matching the 2025 free-night "
        "promotion tiers. Whether the promotion drove these peaks would need to be checked "
        "against promotion redemption records."
    )

# ---- Collapsible data table ----
# (Origin group definitions moved above the chart)
with st.expander("View data table"):
    table = pd.DataFrame({
        "Origin group": ORIGIN_ORDER,
        "Bookings": summary["bookings"].map("{:,}".format).values,
        "Median nights": summary["median_nights"].map("{:g}".format).values,
        f"Bookings of {LONG_STAY_NIGHTS}+ nights": summary["long_stays"].values,
        f"% of group's bookings that were {LONG_STAY_NIGHTS}+ nights":
            summary["long_stay_pct"].map("{:.1%}".format).values,
    })
    st.dataframe(table, hide_index=True, use_container_width=True)
# endregion

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

st.subheader("Figure 2: Global distribution of guest origins")
with st.container(border=True):
    st.write("""
    **How to Read This Chart:** This interactive choropleth map 
    illustrates the global distribution of guest origins at Las 
    Vegas Motorcoach Resort. Use the regional filter to explore
    specific geographic areas, automatically zooming into the 
    selected region and adjusting the color scale to highlight 
    differences in guest counts. Hover over individual countries 
    to view their names and recorded guest bookings.
    """)

    st.markdown("**Things to Keep In Mind:**")
    st.markdown("""
    - **Color Intensity:** Darker colors represent countries with
      higher guest counts, while lighter colors indicate fewer guests.
    - **United States' Influence:** The United States accounts for a
      significant majority of recorded guests, which may dominate the
      color scale and make differences between countries with smaller
      guest counts harder to distinguish.
    - **Cumulative Data:** This visualization provides a cumulative
      overview of geographic origins rather than monthly trends.
    """)

# load and prepare data
df = pd.read_csv("motorcoachdata_new.csv")

# Standardize country codes
df["guest_address_country"] = (
    df["guest_address_country"]
    .astype("string")
    .str.strip()
    .str.upper()
)

cc = coco.CountryConverter()

df["country_iso3"] = cc.convert(
    names=df["guest_address_country"].fillna("").tolist(),
    to="ISO3"
)

# Convert country codes to full country names
df["country_full_name"] = cc.convert(
    names=df["guest_address_country"].fillna("").tolist(),
    to="name_short"
)

# Identify geographic regions
df["region"] = cc.convert(
    names=df["guest_address_country"].fillna("").tolist(),
    to="continent"
)

# Remove invalid or unrecognized country codes
df = df[
    (df["country_iso3"] != "not found") &
    (df["region"] != "not found")
].copy()

# Count booking by country
country_counts = (
    df.groupby(
        ["country_iso3", "country_full_name", "region"]
    )
    .size()
    .reset_index(name="guest_count")
)

# Filter by region
selected_region = st.selectbox(
    "Filter by Region",
    [
        "All Regions (World)",
        "North America",
        "South America",
        "Europe",
        "Asia",
        "Africa",
        "Oceania"
    ],
    index=0
)

# Match dropdown labels to country_converter regions
region_mapping = {
    "North America": "America",
    "South America": "America",
    "Europe": "Europe",
    "Asia": "Asia",
    "Africa": "Africa",
    "Oceania": "Oceania"
}

# Filter the data
if selected_region == "All Regions (World)":
    filtered_counts = country_counts.copy()

elif selected_region in ["North America", "South America"]:
    # Use country_converter's UN regions to separate
    # North America from South America
    country_counts["subregion"] = cc.convert(
        names=country_counts["country_iso3"].tolist(),
        to="UNregion"
    )

    if selected_region == "North America":
        filtered_counts = country_counts[
            country_counts["subregion"].isin([
                "Northern America",
                "Central America",
                "Caribbean"
            ])
        ].copy()

    else:
        filtered_counts = country_counts[
            country_counts["subregion"] == "South America"
        ].copy()

else:
    filtered_counts = country_counts[
        country_counts["region"] == region_mapping[selected_region]
    ].copy()

# create choropleth map
if filtered_counts.empty:
    st.markdown("No booking data is available for this region.")

else:

    # Recalculate maximum for selected region
    max_guests = filtered_counts["guest_count"].max()

    fig = px.choropleth(
        filtered_counts,
        locations="country_iso3",
        locationmode="ISO-3",
        color="guest_count",
        color_continuous_scale="purp",
        range_color=[0, max_guests],

        # Full country names for hover
        custom_data=["country_full_name"],

        labels={
            "guest_count": "Number of Guests"
        }
    )

    # custome hover labels
    fig.update_traces(
        hovertemplate=(
            "Country: %{customdata[0]}<br>"
            "Number of Guests: %{z}"
            "<extra></extra>"
        ),
        marker_line_color="black",
        marker_line_width=0.5
    )

    # automatic regional zoom
    region_views = {
        "All Regions (World)": {
            "scope": "world",
            "projection_type": "natural earth"
        },
        "North America": {
            "scope": "north america",
            "projection_type": "mercator"
        },
        "South America": {
            "scope": "south america",
            "projection_type": "mercator"
        },
        "Europe": {
            "scope": "europe",
            "projection_type": "mercator"
        },
        "Asia": {
            "scope": "asia",
            "projection_type": "mercator"
        },
        "Africa": {
            "scope": "africa",
            "projection_type": "mercator"
        },
        "Oceania": {
            "scope": "world",
            "projection_type": "mercator",
            "center": dict(lat=-20, lon=140),
            "lataxis_range": [-50, 10],
            "lonaxis_range": [105, 180]
        }
    }

    view = region_views[selected_region]

    fig.update_geos(
        visible=True,
        **view,
        showland=True,
        landcolor="#262730",
        showcountries=True,
        countrycolor="#888888",
        showcoastlines=True,
        coastlinecolor="#888888",
        bgcolor="rgba(0,0,0,0)"
    )

    fig.update_layout(
        height=700,
        margin=dict(l=0, r=0, t=60, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="white")
    )

    st.plotly_chart(
        fig,
        width="stretch"
    )

with st.container(border=True):
    st.write("""
    **Key Findings & Insights:** The United States overwhelmingly 
    dominates the resort's geographic guest distribution, accounting 
    for 1,776 of the 1,908 recorded bookings, or approximately 93.1% of the total. 
    This highlights the resort's strong reliance on U.S. visitors, with only a small 
    portion of bookings originating outside the United States.

    Canada represents the second-largest geographic market, reinforcing 
    North America's importance to the resort's overall guest population. 
    Although the resort also attracts visitors from Europe, Australia, and 
    other international locations, these regions only account for a few bookings.

    Overall, the visualization demonstrates that Las Vegas 
    Motorcoach Resort primarily serves a domestic market while 
    maintaining a smaller international presence.
    """)

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━
valid_df = df.copy()

# Total bookings
total_bookings = len(valid_df)

# Count bookings from the United States
us_bookings = (
    valid_df["guest_address_country"]
    .fillna("")
    .astype(str)
    .str.strip()
    .str.upper()
    .isin(["US", "USA", "UNITED STATES"])
    .sum()
)

# Count bookings outside the United States
other_bookings = total_bookings - us_bookings

# Calculate percentages
us_percentage = (
    (us_bookings / total_bookings) * 100
    if total_bookings > 0 else 0
)

other_percentage = (
    (other_bookings / total_bookings) * 100
    if total_bookings > 0 else 0
)

# add summary card for world distribution map
st.markdown("### Global guest distribution")
st.caption(
    "Percentage of recorded bookings originating "
    "from the United States versus other countries"
)

col1, col2 = st.columns(2, gap="medium")

with col1:
    with st.container(border=True):
        st.metric(
            label="United States Bookings",
            value=f"{us_percentage:.1f}%",
            help=f"{us_bookings:,} total bookings"
        )
        st.caption(f"{us_bookings:,} bookings")

with col2:
    with st.container(border=True):
        st.metric(
            label="Outside the United States",
            value=f"{other_percentage:.1f}%",
            help=f"{other_bookings:,} total bookings"
        )
        st.caption(f"{other_bookings:,} bookings")

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━
st.subheader("Figure 3: Total guest distribution across the United States and Canada")

with st.container(border=True):
    st.write("""
    **How to Read This Chart:** This choropleth map displays the total geographic distribution of
    guests traveling from the United States and Canada across the dataset.
    Each state and Canadian province is shaded according to its total
    guest count, allowing users to identify the regions
    contributing the greatest number of visitors. Zoom in and out to
    explore geographic patterns and compare guest origins across
    North America.
    """)

    st.markdown("**Things to Keep In Mind:**")
    st.markdown("""
    - **Color Intensity:** Darker colors indicate higher guest counts,
      while lighter colors represent lower guest counts.
    - **Nevada:** Nevada is outlined in red to indicate the location
      of the resort.
    - **High-Volume Regions:** Differences in guest counts may be less
      visually apparent in regions with relatively few guests compared
      to high-volume states such as California.
    """)

BASE_DIR = Path(__file__).resolve().parent.parent.parent

US_FOLDER = BASE_DIR / "us_states"
CANADA_FOLDER = BASE_DIR / "canadian_providences"
WORLD_FOLDER = BASE_DIR / "world_map"

# the geo.json files containing US & CAN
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

# Standardize state/province abbreviations
df["guest_address_state"] = (
    df["guest_address_state"]
    .astype("string")
    .str.strip()
    .str.upper()
)

# Count guests by state/province
states_population = (
    df["guest_address_state"]
    .value_counts()
    .rename_axis("guest_address_state")
    .reset_index(name="states_population")
)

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

# Create a new column with full state/province names
states_population["region_full_name"] = (
    states_population["guest_address_state"]
    .map(region_names)
    .fillna(states_population["guest_address_state"])
)

# choropleth map
fig = px.choropleth(
    states_population,
    geojson=combined_geojson,
    locations="guest_address_state",
    featureidkey="properties.postal_id",
    color="states_population",
    color_continuous_scale="greens",

    custom_data=["region_full_name"],

    labels={
        "states_population": "Number of Guests",
        "guest_address_state": "Guest State/Province"
    }
)

# Customize hover tooltip
fig.update_traces(
    hovertemplate=(
        "Guest State/Province: %{customdata[0]}<br>"
        "Number of Guests: %{z}"
        "<extra></extra>"
    )
)

# Configure geographic view
fig.update_geos(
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
fig.update_traces(
    marker_line_color="black",
    marker_line_width=0.8
)

# Configure layout
fig.update_layout(
    height=700,
    margin=dict(l=0, r=0, t=60, b=0),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color="white")
)

fig.update_geos(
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

# generate a separate trace strictly for Nevada's thick outline
if nv_geojson:
    nv_border_map = px.choropleth(
        data_frame={"state": ["NV"]}, # Dummy dataframe with just NV
        geojson=nv_geojson,
        locations="state",
        featureidkey="properties.postal_id",
        color_discrete_sequence=["rgba(0,0,0,0)"] # Completely transparent fill so it doesn't cover your data
    )

    # Make the border thick and a highly visible contrasting color (e.g., Bright Red, Gold, Black)
    nv_border_map.update_traces(
        marker_line_width=4,        # Thick border width
        marker_line_color="red", # Stark outline color (change to "black" or "gold" if preferred)
        hoverinfo="skip",            # Keeps the thick line from triggering duplicate tooltips
        hovertemplate=None
    )

    # layer the permanent border directly on top of your main map
    fig.add_traces(nv_border_map.data)

st.plotly_chart(
    fig,
    width="stretch"
)

with st.container(border=True):
    st.write("""
    **Key Findings & Insights:** California represents the largest 
    source of guests traveling to Las Vegas Motorcoach Resort, followed by 
    Washington, Texas, and Nevada. This distribution highlights the 
    importance of western U.S. states to the resort's guest population, 
    particularly those within close proximity to Las Vegas.

    While guest origins are concentrated in the western United States, 
    Florida also stands out as a significant contributor, accounting for 
    approximately 129 bookings despite its greater distance from the resort. 
    This suggests that the resort's appeal extends beyond neighboring states 
    and reaches other major markets across the country.

    Overall, the visualization reveals a strong concentration of 
    guests from western states, alongside notable contributions 
    from more distant places, demonstrating both the resort's regional
    appeal and its broader reach.
    """)

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

# region Figure 4: Monthly arrivals by origin
st.subheader("Figure 4: Monthly arrivals by origin")

with st.container(border=True):
    st.markdown(
        "**How To Read This Chart:** Use the checkboxes to choose which"
        " origins to display. The color and pattern beside each checkbox"
        " match its line. Booking volume shows the number of 2025 check-ins"
        " each month, including one arrival for each booking that checks in and out on the same day."
        " Seasonal pattern shows what share of each origin's annual"
        " arrivals came in each month.\n\n **Keep In Mind:** "
        "In the seasonal pattern (%), each origin's percentages add up to 100% "
        "across the year. Other/unknown combines the smaller regions or bookings "
        "whose origins couldn't be determined")

# region CSV setup for 2025
bookings = load_bookings(include_same_day=True)
month_names = pd.date_range("2025-01-01", periods=12, freq="MS").strftime("%B").tolist()
arrivals = bookings.loc[bookings["start_date"].dt.year.eq(2025)].copy()
arrivals["Month"] = arrivals["start_date"].dt.month
# endregion

# country_converter is the same dependency used by the original analytics file.
TOP_ORIGINS = 10
MIN_ORIGIN_BOOKINGS = 5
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
# Normalize country aliases once per distinct value, not once per row.
cc = coco.CountryConverter()
country = arrivals["guest_address_country"]
country_codes = {value: cc.convert(names=value, to="ISO3", not_found="Unknown")
                 for value in country.dropna().unique()}
codes = arrivals["guest_address_country"].map(country_codes).fillna("Unknown")
names = {code: cc.convert(names=code, to="name_short", not_found=code)
         for code in codes.unique() if code != "Unknown"}
arrivals["Origin"] = codes.map(names).fillna("Unknown")
state_names = {code: name for name, code in US_STATE_ABBR.items()}
state_names.update({"PR": "Puerto Rico", "VI": "U.S. Virgin Islands", "GU": "Guam",
                    "AS": "American Samoa", "MP": "Northern Mariana Islands"})
state_lookup = {key.casefold(): name for code, name in state_names.items() for key in [code, name]}
states = arrivals["guest_address_state"].str.casefold().map(state_lookup).fillna("Unknown state")
arrivals.loc[codes.eq("USA"), "Origin"] = states[codes.eq("USA")] + ", US"

if arrivals.empty:
    st.info("No arrivals found for 2025.")
else:
    totals = arrivals["Origin"].value_counts()
    eligible = ~totals.index.to_series().str.startswith("Unknown")
    top = totals.loc[totals.ge(MIN_ORIGIN_BOOKINGS) & eligible].head(TOP_ORIGINS).index
    arrivals["Origin group"] = arrivals["Origin"].where(arrivals["Origin"].isin(top), "Other / unknown")
    counts = arrivals.groupby(["Origin group", "Month"]).size().unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0)
    medians = arrivals.groupby(["Origin group", "Month"])["Stay nights"].median().unstack().reindex(index=counts.index, columns=range(1, 13))
    totals = counts.sum(axis=1)
    order = totals.sort_values(ascending=False, kind="stable").index.tolist()
    order = [v for v in order if v != "Other / unknown"] + (["Other / unknown"] if "Other / unknown" in order else [])
    share = counts.div(totals, axis=0) * 100
    # Selectors were created with
    # A Streamlit selector replaces the original Plotly buttons for easier editing.
    view = st.radio(
        "Display",
        ["Booking volume", "Seasonal pattern (%)"],
        horizontal=True,
        key="origin_view_g1",
    )

    origin_colors = [
        "#56B4E9",  # Sky blue
        "#FFAD42",  # Orange
        "#44D7A8",  # Mint green
        "#BEA2FF",  # Lavender
        "#FF86C2",  # Pink
        "#FF817A",  # Coral
        "#839EFF",  # Periwinkle
        "#B4E376",  # Lime
        "#FFD0A6",  # Peach
        "#54DCEB",  # Cyan
    ]
    line_patterns = ["solid", "8px,5px", "2px,4px", "8px,4px,2px,4px"]
    origin_styles = {}
    selected_origins = []

    with st.expander("Choose which origins to display", expanded=True):
        for i, origin in enumerate(order):
            color = origin_colors[i % len(origin_colors)]
            if origin == "Canada":
                color = "#F0E442"
            elif origin == "Other / unknown":
                color = "#CDD5DF"

            pattern = line_patterns[i % len(line_patterns)]
            origin_styles[origin] = (color, pattern)
            svg_pattern = "none" if pattern == "solid" else pattern.replace("px", "")

            swatch = f"""
               <svg xmlns="http://www.w3.org/2000/svg"
                    width="88" height="26" viewBox="0 0 88 26">
                 <line x1="4" y1="13" x2="84" y2="13"
                       stroke="{color}" stroke-width="4"
                       stroke-dasharray="{svg_pattern}" />
                 <circle cx="44" cy="13" r="5" fill="{color}" />
               </svg>
               """

            swatch_col, checkbox_col = st.columns([2, 9], vertical_alignment="center")
            swatch_col.image(swatch.strip(), width=88)

            initially_checked = (
                    (origin != "Other / unknown" and i < 6) or len(order) == 1
            )
            if checkbox_col.checkbox(
                    f"{origin} (Total Bookings: {totals[origin]:,})",
                    value=initially_checked,
                    key=f"origin_g1_visible_{origin}",
            ):
                selected_origins.append(origin)

    if selected_origins:
        show_volume = view == "Booking volume"
        y_label = "Arrivals" if show_volume else "Share (%)"
        plot_data = (counts if show_volume else share).loc[selected_origins].T
        plot_data.index = month_names

        fig = px.line(
            plot_data,
            markers=True,
            labels={"index": "Month", "value": y_label, "variable": "Origin"},
        )

        for trace in fig.data:
            origin = trace.name
            color, pattern = origin_styles[origin]
            trace.name = f"{origin} (Total Bookings: {totals[origin]:,})"
            trace.line.update(color=color, dash=pattern)
            trace.marker.color = color
            trace.customdata = list(
                zip(counts.loc[origin], share.loc[origin])
            )
            trace.hovertemplate = (
                "%{x}<br>Arrivals: %{customdata[0]}"
                "<br>Share of Arrivals: %{customdata[1]:.1f}%"
                "<extra>%{fullData.name}</extra>"
            )

        fig.update_layout(hovermode="x unified", showlegend=False)
        fig.update_xaxes(categoryorder="array", categoryarray=month_names)
        fig.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig, width="stretch", key="origin_arrivals_g1")

        if not show_volume:
            st.caption("For each origin, its monthly shares add up to 100% across 2025.")
    else:
        st.info("Select at least one origin to display the chart.")

    if len(top):
        first = top[0]
        monthly = counts.loc[first]
        peak_months = ", ".join(month_names[m - 1] for m in monthly[monthly.eq(monthly.max())].index)
        takeaway = (
            f"**What It Shows:** {first} had the most check-ins among the named origins "
            f"in 2025 (**{totals[first]:,}**). Its highest monthly count was "
            f"**{monthly.max():,}** check-ins in **{peak_months}**."
        )
        if len(top) > 1:
            second = top[1]
            takeaway += f" {second} ranked second with **{totals[second]:,}** check-ins."
        with st.container(border=True):
            st.markdown(takeaway)
# endregion

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━
# region Market advice: Guest Origins
# Placed at the bottom of the Guest Origins tab, after all figures.
# If the data changes, update the numbers in this text.

st.subheader("Market advice")
with st.container(border=True):
    st.markdown(
        "The advice below is based on 2025 booking data. It reflects the **number of "
        "bookings**, not revenue or profit."
    )
    st.markdown(
        "**1. To attract long-term guests, focus on guests from Canada and cold northern "
        "US states.**  \n"
        "Guests from Canada and Cold US stay 21+ nights in **7.0%** and **6.6%** of their "
        "bookings, about **twice** the rate of Warm/Nearby US guests (**3.3%**) (see Figure 1). "
        "If the resort wants more long-stay bookings, these two groups are the best ones to "
        "reach first. Because Canada has relatively few bookings (86), this trend should be "
        "confirmed with future data."
    )
    st.markdown(
        "**2. Make the 30-night offer the lead offer for these two groups.**  \n"
        "At 30 nights, the share of bookings from Cold US and Canadian guests is clearly "
        "higher than from Warm/Nearby US guests (see Figure 1). Marketing aimed at these two "
        "groups can feature the 30-night free-night offer."
    )
    st.markdown(
        "**3. California is the core market, so marketing budget should go there first.**  \n"
        "California arrivals were highest in **October, "
        "December, and April**. We suggest starting campaigns 1–2 months before these peaks, "
        "for example in **September and March**, to reach guests while they are planning "
        "their trips."
    )
# endregion