import streamlit as st
import calendar
import country_converter as coco
from data_loader import load_bookings
import pandas as pd
import plotly.express as px
from plotly.subplots import make_subplots
import us

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━
#Shared setting between both groups

GUEST_GROUP = "Lot Nights Booked by Guests / Renters"
OWNER_GROUP = "Lot Nights Booked by Owners"
ALL_ARRIVALS = "All arrivals"
GROUPS = [GUEST_GROUP, OWNER_GROUP]
FILTER_OPTIONS = [ALL_ARRIVALS] + GROUPS

GROUP_COLORS = {
    GUEST_GROUP: "#0072B2",
    OWNER_GROUP: "#E69F00",
}
GROUP_PATTERNS = {
    GUEST_GROUP: "",
    OWNER_GROUP: "/",
}
PATTERN_STYLE = dict(fillmode="overlay", fgcolor="#242424", size=10, solidity=0.3)

OWNER_LABELS = [
    "owner", "owners", "owner stay", "owner use",
    "owner booking", "owner reservation",
]
GUEST_LABELS = [
    "rent", "rental", "rentals", "renter", "renters",
    "rental stay", "rental stays", "rental booking", "rental bookings",
    "rental reservation", "rental reservations",
    "guest", "guests", "guest stay", "guest booking", "guest reservation",
]

BOOKING_GROUPS = dict.fromkeys(GUEST_LABELS, GUEST_GROUP)
BOOKING_GROUPS.update(dict.fromkeys(OWNER_LABELS, OWNER_GROUP))

def booking_group(booking_types):
    return (
        booking_types.str.casefold()
        .str.replace(r"[_\s-]+", " ", regex=True)
        .str.strip()
        .map(BOOKING_GROUPS)
    )


def padded_axis_top(values):
    """Leave 5% of the plotting height above the largest value."""
    peak = values.max()
    if pd.isna(peak) or peak <= 0:
        return 1.0
    return float(peak) / 0.95


def monthly_mean_stay(rows):
    return rows.groupby("Month")["Stay nights"].mean().reindex(range(1, 13))


# region CSV setup for 2025
bookings = load_bookings()
start, end = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-01-01")
months = pd.date_range(start, end, freq="MS", inclusive="left")
month_names = months.strftime("%B").tolist()
arrivals = bookings.loc[bookings["start_date"].dt.year.eq(2025)].copy()
arrivals["Month"] = arrivals["start_date"].dt.month
# end of this

st.header("Guest Occupancy")
st.write("Examine guest occupancy patterns, including the length of guest stays "
"and how occupancy varies over time. Identify trends in short and long-term stays, " 
"periods of high demand, and opportunities to better understand guest patterns.")

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━
df = pd.read_csv("motorcoachdata_new.csv")

# Total bookings (excluding 2 test bookings)
total_bookings = len(df) - 2

# Convert arrival and departure dates
df["start_date"] = pd.to_datetime(
   df["start_date"], errors="coerce"
)

df["end_date"] = pd.to_datetime(
   df["end_date"], errors="coerce"
)

# Average length of stay in nights
df["length_of_stay"] = (
   df["end_date"] - df["start_date"]
).dt.days

valid_stays = df.loc[
   df["length_of_stay"] >= 0, "length_of_stay"
]

average_stay = (
   f"{valid_stays.mean():.1f} nights"
   if not valid_stays.empty
   else "N/A"
)

# Find peak arrival month
monthly_arrivals = (
   df.dropna(subset=["start_date"])
   .groupby(df["start_date"].dt.month)
   .size()
)

peak_month = (
   calendar.month_name[int(monthly_arrivals.idxmax())]
   if not monthly_arrivals.empty
   else "N/A"
)

# Find top state of origin
state_counts = (
    df.loc[
        df["guest_address_country"].str.strip().str.upper().eq("US"),
        "guest_address_state"
    ]
    .dropna()
    .astype(str)
    .str.strip()
    .str.upper()
    .value_counts()
)

top_state = (
    state_counts.index[0]
    if not state_counts.empty
    else "N/A"
)

# Convert state abbreviation to full name
if top_state != "N/A":
    state = us.states.lookup(top_state)
    top_state_name = state.name if state else top_state
else:
    top_state_name = "N/A"

st.markdown("### Guest & Booking Overview")
st.caption("Key insights from Las Vegas Motorcoach Resort booking dataset")

# First row
col1, col2 = st.columns(2, gap="medium")

with col1:
   with st.container(border=True):
       st.metric(
           label="Total Booking Count",
           value=f"{total_bookings:,} bookings"
       )

with col2:
   with st.container(border=True):
       st.metric(
           label="Average Length of Stay",
           value=average_stay
       )

# Second row
col3, col4 = st.columns(2, gap="medium")

with col3:
   with st.container(border=True):
       st.metric(
           label="Top Guest State of Origin",
           value=top_state_name
       )

with col4:
   with st.container(border=True):
       st.metric(
           label="Peak Arrival Month",
           value=peak_month
       )

st.divider()

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

st.subheader("Figure 1: Monthly lot nights and mean stay")

with st.container(border=True):
    st.markdown("**How To Read This Chart:** The bars show how many lot nights renters and owners occupied each month, "
        "read the bars against the left axis. The mint colored line shows the average full stay for bookings "
        "checked in that month, which is read against the right axis.\n\n"
        "**Keep In Mind:** "
        "One lot occupied for three nights adds to three lot nights. A stay that is over one month"
        " contributes to each months lot nights, but the full length goes into the average for its check-in month for the average stay. "
        "The bars exclude the checkout day.")




@st.cache_data
def monthly_lot_nights(bookings, start, end, groups):
    # Include carry-in stays and exclude checkout day.
    active = bookings.loc[
        bookings["start_date"].lt(end) & bookings["end_date"].gt(start)
    ].copy()
    active["Arrival group"] = booking_group(active["Booking type"])
    active = active.dropna(subset=["Arrival group"])

    active["Night"] = [
        pd.date_range(max(check_in, start), min(checkout, end), inclusive="left")
        for check_in, checkout in zip(active["start_date"], active["end_date"])
    ]
    nights = (
        active[["property_code", "Arrival group", "Night"]]
        .explode("Night")
        .dropna(subset=["Night"])
    )

    # Count each lot-night once if all recognized bookings agree on its group.
    lot_nights = (
        nights.groupby(["property_code", "Night"])["Arrival group"]
        .agg(["first", "nunique"])
        .reset_index()
    )
    lot_nights = lot_nights.loc[lot_nights["nunique"].eq(1)].copy()
    lot_nights["Month"] = pd.to_datetime(lot_nights["Night"]).dt.month

    return pd.crosstab(lot_nights["Month"], lot_nights["first"]).reindex(
        index=range(1, 13), columns=groups, fill_value=0
    )

occupancy_group = st.selectbox(
    "Show arrivals for", FILTER_OPTIONS, key="occupancy_arrival_group"
)
selected_groups = GROUPS if occupancy_group == ALL_ARRIVALS else [occupancy_group]

night_counts = monthly_lot_nights(bookings, start, end, GROUPS)
arrival_groups = booking_group(arrivals["Booking type"])
mean_stay = monthly_mean_stay(arrivals.loc[arrival_groups.isin(selected_groups)])

fig = make_subplots(specs=[[{"secondary_y": True}]])

for group in selected_groups:
    fig.add_bar(
        x=month_names,
        y=night_counts[group],
        name=group,
        marker=dict(
            color=GROUP_COLORS[group],
            pattern=dict(shape=GROUP_PATTERNS[group], **PATTERN_STYLE),
        ),
        secondary_y=False,
    )

fig.add_scatter(
    x=month_names,
    y=mean_stay,
    mode="lines+markers",
    name="Average Length of Stay",
    connectgaps=False,
    line=dict(color="#65F0CF", width=3),
    secondary_y=True,
)

fig.update_layout(
    barmode="stack",
    hovermode="closest",
    template="plotly_dark",
    legend=dict(orientation="h", y=1.08),
    margin=dict(t=130),
)
fig.update_xaxes(
    title="Month", type="category", categoryorder="array", categoryarray=month_names,
    range=[-0.5, len(month_names) - 0.5], autorange=False,
)
fig.update_yaxes(
    title="Occupied Lot-Nights",
    range=[0, padded_axis_top(night_counts.sum(axis=1))],
    autorange=False, secondary_y=False,
)
fig.update_yaxes(
    title="Average Length of Stay (nights)", range=[0, padded_axis_top(mean_stay)],
    autorange=False, showgrid=False, secondary_y=True,
)
#Creates hover
fig.update_traces(
    hovertemplate=(
        "Month: %{x}<br>"
        "Booking group: %{fullData.name}<br>"
        "Occupied lot-nights: %{y:,.0f}"
        "<extra></extra>"
    ),
    selector=dict(type="bar"),
)

fig.update_traces(
    hovertemplate=(
        "Arrival month: %{x}<br>"
        "Average length of stay: %{y:.1f} nights"
        "<extra></extra>"
    ),
    selector=dict(type="scatter", name="Average Length of Stay"),
)
st.plotly_chart(fig, width="stretch", theme=None, key="occupancy_1d")

with st.container(border=True):
    st.markdown("**What It Shows:** March, October, November, and December"
                " were the busiest months. October was the busiest month "
                "with 1500 booked nights. On the other hand, July and August were the "
                "quietest months with 400 and 350 booked nights respectively.\n\n"
                "**January arrivals stayed the longest.**  Even though January only had 600 booked nights, "
                " owners and guests, on average, stayed 15 nights. July bookings "
                "stayed the shortest amount of time, with an average stay of 3 nights.\n\n"
                "**Owners accounted for 56% of all bookings in November.** While guests and renters accounted for a larger share in most other months. ")

st.caption(
    "Checkout day is excluded. Each lot-night counts once when its bookings "
    "agree on the group. Mean stay uses the full stay of arrivals in the "
    "selected group, grouped by check-in month. The right axis adjusts to these monthly means."
)
# endregion

# ━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━━━━━⊱⋆⊰━━━━

# Figure 2: Arrivals by lot tier, with guest/owner filter
st.subheader("Figure 2: Arrivals by lot tier")


with st.container(border=True):
    st.markdown("**How To Read This Chart:** Each bar shows how many bookings "
        "in 2025 were checked in at Bronze, Silver, Gold, or Diamond lots. For context, "
                "there are a total of 158 lots, 35 Bronze (22% of total), 48 Silver (30%), 50 Gold (32%), 25 Diamond (16%). "
        " The blue bar shows guests and renters, and striped orange shows owners."
        " The dropdown can be used to compare both groups or just look at one.\n\n"
        "**Keep In Mind:** Each booking counts once on its check-in date, regardless of the length of the stay"
                ". There are a different number of lots, so a taller bar shows more check-ins overall.")

TIERS = ["Bronze", "Silver", "Gold", "Diamond"]
LOT_CATEGORIES = {}  # Optional verified overrides, e.g. {"LOT001": "Gold"}.

matches = (
    bookings["property_area_groups"]
    .fillna("")
    .str.casefold()
    .str.findall(r"\b(bronze|silver|gold|diamond)\b")
)
candidates = matches.map(
    lambda values: values[0].title() if len(set(values)) == 1 else None
)
pairs = pd.DataFrame({"Lot": bookings["property_code"], "Tier": candidates}).dropna()
tier_map = pairs.drop_duplicates("Lot").set_index("Lot")["Tier"].to_dict()
tier_map.update(LOT_CATEGORIES)

tier_data = arrivals.copy()
tier_data["Lot tier"] = tier_data["property_code"].map(tier_map)
tier_data["Arrival group"] = booking_group(tier_data["Booking type"])
tier_data = tier_data.dropna(subset=["Lot tier", "Arrival group"])

breakdown = pd.crosstab(tier_data["Lot tier"], tier_data["Arrival group"]).reindex(
    index=TIERS, columns=GROUPS, fill_value=0
)

tier_labels = {
    ALL_ARRIVALS: "All arrivals",
    GUEST_GROUP: "Bookings by Guests",
    OWNER_GROUP: "Bookings by Owners",
}

tier_group = st.selectbox(
    "Show arrivals for",
    FILTER_OPTIONS,
    format_func=tier_labels.__getitem__,
    key="tier_arrival_group",
)
selected_groups = GROUPS if tier_group == ALL_ARRIVALS else [tier_group]
fig = px.bar(
    breakdown,
    x=breakdown.index,
    y=selected_groups,
    barmode="stack",
    text_auto=True,
    labels={"value": "Arrivals", "variable": "Arrival group"},
    color_discrete_map=GROUP_COLORS,
    pattern_shape="variable",
    pattern_shape_map=GROUP_PATTERNS,
)
fig.update_xaxes(
    title="Lot tier", type="category", categoryorder="array", categoryarray=TIERS,
    range=[-0.5, len(TIERS) - 0.5], autorange=False,
)
fig.update_traces(marker_pattern=PATTERN_STYLE)
fig.update_traces(
    textposition="inside",
    insidetextanchor="middle",
    insidetextfont=dict(
        color="#FFFFFF",
        size=13,
        weight=500,
    ),
    selector=dict(type="bar", name=OWNER_GROUP),
)

#Change hover
#Update Y-axis
fig.update_layout(hovermode="closest")
fig.update_traces(
    hovertemplate=(
        "Lot tier: %{x}<br>"
        "Arrival Group: %{fullData.name}<br>"
        "Arrivals: %{y:,d}"
        "<extra></extra>"
    ),
    selector=dict(type="bar"),
)
fig.update_yaxes(
    title_text="Bookings by Guests and Owners",
    range=[0, padded_axis_top(breakdown.sum(axis=1))],
    autorange=False,
)

for trace in fig.data:
    trace.name = tier_labels[trace.name]
st.plotly_chart(fig, width="stretch", key="tier_arrivals_3a")

with st.expander("Guest / owner breakdown"):
    displayed = breakdown[selected_groups].rename(columns=tier_labels)
    displayed["Total"] = displayed.sum(axis=1)

    st.dataframe(displayed, use_container_width=True) # BRIAR CHANGED BC ERROR
with st.container(border=True):
    st.markdown("**What It Shows:**"
                " Diamond lots were the most popular overall, with 541 total check-ins, about one-third of all check-ins shown."
                "\n\n **Guests accounted for most check-ins across every tier.**"
                " Guests made up 86% of check-ins."
                "\n\n **Bronze lots are the least popular with both Guests and Owners.** Although Bronze lots make up 22%"
                " of the total lot count, only 12% of bookings made by owners were made for Bronze lots, and 20% for guests. "
                "On the other hand, Diamond lots only account for 16% of the total lots but make up 35% "
                "of the bookings made by owners and 33% of the bookings made by guests. ")


# region Market Advice
st.subheader("Market advice")

with st.container(border=True):
    st.markdown(
        "The advice below is based on 2025 booking data. It reflects the "
        "**number of bookings**, not revenue or profit.\n\n"

        "**1. Review Diamond lot pricing and availability.**  \n"
        "Diamond lots make up only **16% of all lots**, yet they account for **33% of guest "
        "bookings** and **35% of owner bookings** (see Figure 2). The resort could consider "
        "reviewing peak-season pricing or encouraging more Diamond owners to offer their "
        "lots for rent.\n\n"

        "**2. Promote Bronze lots as a value option.**  \n"
        "Bronze lots make up **22% of all lots** but account for only **20% of guest "
        "bookings** and **12% of owner bookings**, making them the least popular tier "
        "(see Figure 2). Promoting them as a value option, especially during slow periods, "
        "may help fill them.\n\n"

        "**3. Offer winter long-stay packages in January.**  \n"
        "January had fewer total lot nights, but its arrivals stayed the longest, at "
        "**15 nights on average** (see Figure 1). Long-stay packages or monthly rates could "
        "appeal to these guests.\n\n"

        "**4. Schedule maintenance in July and August, and use short-stay promotions.**  \n"
        "These months had the fewest lot nights (about **400 and 350**), and July had the "
        "shortest average stay, at **3 nights** (see Figure 1)."
    )
# endregion