import streamlit as st

# Configure dashboard
st.set_page_config(
    page_title="Las Vegas Motorcoach Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Customize sidebar navigation font sizes
st.markdown("""
<style>
# CHANGE BC FOLLOWING CODE OVERRIDES THAT

# Increase navigation page names
[data-testid="stSidebarNav"] a span {
    font-size: 18px !important;
    font-weight: 500 !important;
}

# Increase sidebar section headings (Introduction, Graphs)
[data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"] {
    font-size: 20px !important;
    font-weight: 700 !important;
}

# Increase navigation icons
[data-testid="stSidebarNav"] a {
    font-size: 18px !important;
}

# Add spacing between navigation items
[data-testid="stSidebarNav"] li {
    margin-bottom: 8px !important;
}

/* Regular Markdown text */
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
    font-weight: 400 !important;
}

/* Bold Markdown text */
[data-testid="stMarkdownContainer"] strong,
[data-testid="stMarkdownContainer"] b {
    font-weight: 900 !important;
    color: #FFFFFF !important;
}

/* Headings */
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3 {
    font-weight: 800 !important;
}

</style>
""", unsafe_allow_html=True)

# Create navigation pages
pages = {
    "Introduction": [
        st.Page(
            "pages/introduction/project_overview.py",
            title="Project Overview",
            icon="🏠",
            default=True
        ),
        st.Page(
            "pages/introduction/about_data.py",
            title="About the Data",
            icon="📁"
        ),
        st.Page(
            "pages/introduction/meet_team.py",
            title="Meet the Team",
            icon="👥"
        ),
    ],

    "Graphs": [
        st.Page(
            "pages/analytics/guest_occupancy.py",
            title="Guest Occupancy",
            icon="📊"
        ),
        st.Page(
            "pages/analytics/guest_arrivals.py",
            title="Guest Arrivals",
            icon="📅"
        ),
        st.Page(
            "pages/analytics/guest_origins.py",
            title="Guest Origins",
            icon="🌎"
        ),
    ]
}

# Display navigation in sidebar
pg = st.navigation(
    pages,
    position="sidebar",
    expanded=True
)

# Run selected page
pg.run()