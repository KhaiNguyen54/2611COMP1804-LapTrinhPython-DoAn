from pathlib import Path

import streamlit as st


ASSETS = Path(__file__).parent / "assets" / "villa"


def render():
    st.title("Tham quan biệt thự sân vườn")
    st.caption("Phối cảnh minh họa cho đồ án giá nhà Melbourne.")
    mode = st.radio("Chế độ xem", ("Phim tham quan", "Khám phá 3D"), horizontal=True)
    if mode == "Phim tham quan":
        st.video(str(ASSETS / "Villa-tour.mp4"))
    else:
        st.iframe(ASSETS / "tour.html", height=530, alt="Tham quan biệt thự 3D")
