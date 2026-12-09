import streamlit as st
import pandas as pd
from pathlib import Path

st.markdown("""
<style>
/* Increase font size of expandable section titles */
div[data-testid="stExpander"] summary p {
    font-size: 22px !important;
    font-weight: 600 !important;
}

/* Allow metric values to wrap onto multiple lines */
div[data-testid="stMetricValue"] {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
}

div[data-testid="stMetricValue"] > div {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
    overflow-wrap: break-word !important;
}
</style>
""", unsafe_allow_html=True)

BASE_DIR = Path(__file__).resolve().parent.parent.parent

CLEANED_FILE = BASE_DIR / "motorcoachdata_new.csv"
README_FILE = BASE_DIR / "README.md"

@st.cache_data
def load_csv(file_path):
    return pd.read_csv(file_path)

@st.cache_data
def load_data_dictionary(file_path):
    text = file_path.read_text(encoding="utf-8")
    section = text.split("## Data Dictionary", 1)[1]   # 只要这个标题后面的内容
    section = section.split("\n## ", 1)[0]             # 遇到下一个大标题就停
    return section

cleaned_df = load_csv(CLEANED_FILE)

st.title("About the Data")

st.write("""
Explore the processes behind our analysis, including data 
preparation, cleaning techniques, and our comprehensive 
data dictionary.
""")

st.header("Dataset Overview")

with st.container(border=True):

    st.write("""
    The dashboard analyzes motorcoach booking records
    to explore guest origins, arrival patterns, and
    length-of-stay trends.
    """)

    total_records = len(cleaned_df) - 2
    total_variables = len(cleaned_df.columns) 

    dates = pd.to_datetime(
        cleaned_df["start_date"],
        errors="coerce"
    ).dropna()

    date_range = (
        f"{dates.min():%b %Y} – {dates.max():%b %Y}"
        if not dates.empty
        else "N/A"
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Total Records", f"{total_records:,}")

    with col2:
        st.metric("Variables", total_variables)

    with col3:
        st.metric("Date Range", date_range)

st.header("Explore the Data")

with st.expander("Data Dictionary", expanded=False):

    st.write("""
    The data dictionary lists the 14 original fields provided by
    the resort, including each field's meaning, data type, and
    format. Fields we created during our analysis (such as dates
    split into month, day, and year) are described in the
    Methodology section below.
    """)

    if README_FILE.exists():
        st.markdown(load_data_dictionary(README_FILE))
    else:
        st.info("Data dictionary has not been added yet.")

st.header("Methodology")

with st.expander("Data Cleaning & Preparation"):

    st.write("""
    Before developing the dashboard, our team reviewed 
    and prepared the dataset to ensure consistency, 
    accuracy, and compatibility with our visualizations. 
    Although the original dataset was relatively clean, we 
    performed several additional steps to address missing information, 
    standardize geographic data, and improve how dates were processed.
    """)

    st.markdown("**Data Validation & Cleaning**")

    st.write("""
    We reviewed the dataset to identify legitimate bookings with 
    missing information, such as country, state, or other guest details. 
    When sufficient contextual information was available, we inferred missing 
    values using existing booking information. For example, if a guest's country 
    was missing but their state was listed as "CA" (California), we could 
    reasonably identify the country as the United States.
    """)

    st.markdown("**Data Transformation & Standardization**")

    st.write("""
    To ensure compatibility with our geographic visualizations, 
    we standardized country codes using Python libraries such as 
    country_converter, converting the resort's two-letter country 
    abbreviations into three-letter codes where needed. We also 
    clarified regional abbreviations, such as "BC" for British Columbia, 
    to ensure geographic locations were interpreted correctly.

    Additionally, we created six new columns by separating the 
    original booking start and end dates into individual month, 
    day, and year fields. For example, a start date of 11/20/2025 
    was separated into *start_month* = November, *start_day* = 20, and 
    *start_year* = 2025. These transformations made it easier to filter, 
    group, and visualize booking activity across different months and geographic regions.
    """)

with st.expander("Data Limitations & Considerations"):

    st.markdown("""
    During our analysis, we identified an outlier within 
    the guest type category that differed from the other 
    classifications in the dataset. To improve the clarity of 
    our visualizations, we decided to exclude this outlier from 
    the relevant analyses, allowing for a more accurate representation 
    of the most common guest types and overall trends.
    
    Additionally, we discovered several test entries created 
    by the resort that were included in the original dataset. 
    To ensure that our summary statistics accurately reflect 
    actual resort activity, we excluded these entries from the 
    total counts displayed in our dashboard's summary card. 
    These test entries are also automatically excluded from our 
    geographic visualizations because their associated countries 
    do not correspond to valid locations.
    
    For total lot counts, we relied on estimates from our stakeholders 
    for lot counts in 2025.
    """)