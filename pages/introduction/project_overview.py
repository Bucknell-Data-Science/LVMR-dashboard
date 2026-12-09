import streamlit as st

st.title("Las Vegas Motorcoach Resort")
st.subheader("Guest Analytics Dashboard")

st.divider()

st.header("About the Project")

st.write("""This project’s stakeholder, the Las Vegas Motorcoach Resort, sells and rents luxury motorcoach lots. This project aims to help the stakeholder increase bookings and emphasize the resort’s luxury experience. The team aims to do this by cleaning and analyzing a full year of rental records to identify peak seasons, create website improvements, and analyze visitor stay patterns. Through this, our team will deliver resort management with actionable solutions to improve pricing and marketing, while providing tips to improve their online presence, showcasing their premier perks to potential guests.""")

st.divider()

st.header("Project Objectives")

col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("📊 Guest Occupancy")
    st.write("""
    Understand occupancy patterns and
    identify seasonal trends.
    """)

with col2:
    st.subheader("📅 Guest Arrivals")
    st.write("""
    Examine arrival trends and
    changes in guest demand.
    """)

with col3:
    st.subheader("🌎 Guest Origins")
    st.write("""
    Explore the geographic distribution
    of resort guests.
    """)

st.divider()

st.header("Explore the Dashboard")

st.write("""
Use the navigation menu on the left to explore
the different sections of the dashboard.

Each analytical section contains interactive
visualizations designed to highlight important
patterns and trends.
""")
