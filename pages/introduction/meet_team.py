import streamlit as st
from PIL import Image, ImageOps
from pathlib import Path

st.title("Meet the Team")

st.write("""
Get to know the data science team, 
our data science faculty mentor, and the 
Las Vegas Motorcoach Resort stakeholder who
worked hard to bring this project to life.
""")

# ADD YOUR PHOTOS IN THIS FOLDER
IMAGE_FOLDER = Path(__file__).resolve().parent / "profile_images"

st.header("Data Science Team")

st.write("""
Our team consists of three data science student fellows from Bucknell
University's Dominguez Center for Data Science. Together, we
collaborated on data cleaning, analysis, and the
development of an interactive dashboard to communicate
important findings.
""")

team_members = [
    {
        "name": "Briar Bryant",
        "role": "Senior Data Science Fellow",
        "image": "briar_photo.JPG",
        "bio": (
            "Class of 2029, Computer Science and Data Science student at "
            "Bucknell University."
        ),
        "contributions": (
            "Cleaned and prepared the dataset, developed "
            "the central Streamlit dashboard and its sections, "
            "and created summary cards. Designed various guest "
            "distribution visualizations, including choropleth "
            "maps comparing guest origins across U.S. states, "
            "Canadian provinces, Europe, and the rest of the world. "
            "Additionally, investigated the potential relationship "
            "between U.S. and Canadian fuel prices and guest travel "
            "patterns in 2025."
        )
    },
    {
        "name": "Cindy Qin", 
        "role": "Data Science Fellow",
        "image": "cindy.jpg",
        "bio": (
            "Class of 2028, Computer Science and Engineering major with a minor in Mathematics at Bucknell University."
        ),
        "contributions": (
            "Built a central 2025 calendar of U.S. and Canadian holidays, the Las Vegas events the "
            "resort targets in its advertising, and the resort's own events. "
            "Developed the charts and analysis on check-in patterns and length of stay, including a "
            "comparison of stay length across guest groups. "
            "Helped design the dashboard structure."
        )
    },
    {
        "name": "Ivan Enriquez Contreras Fuentes",
        "role": "Data Science Fellow",
        "image": "Ivan_Mogs.jpg",
        "bio": (
            "Class of 2029, Electrical Engineering student with intended minors in Physics & Mathematics at Bucknell University. "
        ),
        "contributions": (
            "Used Python, Streamlit, and Plotly to analyze booking trends and guest habits. "
            "Explored the data set and iterated through chosen visualizations to make trends easy to see . Specifically working on "
            "monthly lot nights and mean stay, as well as an analysis on arrivals by lot tier."
        )
    }
]

cols = st.columns(3, gap="medium")

for col, member in zip(cols, team_members):
    with col:
        with st.container(border=True):

            image_path = IMAGE_FOLDER / member["image"]

            if image_path.exists():
                img = Image.open(image_path)
                img = ImageOps.exif_transpose(img)

                img = ImageOps.fit(
                    img,
                    (600, 750),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5)
                )

                st.image(img, use_container_width=True)
            else:
                st.caption("Photo coming soon")

            st.subheader(member["name"])
            st.caption(member["role"])

            st.markdown("**About**")
            st.write(member["bio"])

            st.markdown("**Project Contributions**")
            st.write(member["contributions"])

st.divider()
st.header("Project Stakeholder")

st.write("""
This project was developed in collaboration with the 
Las Vegas Motorcoach Resort and a stakeholder who 
serves as a volunteer board member, providing valuable 
context, guiding our research question, and helping 
align our analysis with the resort’s needs and interests.
""")

stake_col1, stake_col2 = st.columns([1, 3], gap="large")

with stake_col1:
    stakeholder_image = IMAGE_FOLDER / "laurie-headshot.jpg"

    if stakeholder_image.exists():
        st.image(str(stakeholder_image), use_container_width=True)
    else:
        st.caption("Stakeholder photo coming soon")

with stake_col2:
    st.subheader("Laurie Nelson")
    st.caption("Project Stakeholder | Las Vegas Motorcoach Resort")

    st.markdown("**About**")
    st.write("""
    Laurie Nelson is a retired Director and Chief Engineer for Lockheed Martin Space Systems 
    after 36 years in Aerospace designing, building and testing satellites. She volunteers with her community association and 
    also supports several Bucknell ECE and data science programs through career discussions and onsite engagements. 
    """)

st.divider()
st.header("Data Science Mentor")

st.write("""
Our Data Science mentor provided guidance throughout the project,
supporting the team's analytical approach, research process,
and development of meaningful insights.
""")

mentor_col1, mentor_col2 = st.columns([1, 3], gap="medium")

with mentor_col1:
    mentor_image = IMAGE_FOLDER / "Claire_Cahoon-photo.JPG"

    if mentor_image.exists():
        st.image(str(mentor_image), use_container_width=True)
    else:
        st.caption("Mentor photo coming soon")

with mentor_col2:
    st.subheader("Claire Cahoon")
    st.caption("Data Scientist | Dominguez Center for Data Science")
    
    st.markdown("**About**")
    st.write("""
    Claire Cahoon holds a B.A. in English from Ithaca College and an M.S. 
    in Information Science from the UNC Chapel Hill School of Information and 
    Library Science. She has worked at Bucknell since 2022, first in Bertrand 
    Library's Digital Pedagogy & Scholarship department, and now as a Data Scientist 
    in the Dominguez Center for Data Science.
    """)