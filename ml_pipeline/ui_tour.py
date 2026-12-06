"""Interactive architecture exhibit; separate from Melbourne pricing data and ML."""
from pathlib import Path

import streamlit as st

_ASSETS = Path(__file__).parent / "static" / "tour"
HOUSES = {"courtyard": "Nhà sân trong", "terrace": "Nhà phố Victorian"}
_WORKSPACE_KEYS = {"main_tab", "architecture_selection"}


def available_houses():
    """Do not advertise tours whose assets have not been bundled."""
    return [
        house for house in HOUSES
        if all((_ASSETS / house / file).is_file() for file in ("house.glb", "tour.json"))
    ]


def open_tour():
    # Widget-associated entries can be removed after the navigation rerun.
    # Preserve only the presentation and prediction keys, not any user credentials.
    state = st.session_state
    if state.get("studio_workspace_open", False):
        state["studio_tour_snapshot"] = {
            key: state[key] for key in state
            if key.startswith("pred_") or key in _WORKSPACE_KEYS
        }
    state["studio_tour_open"] = True


def close_tour():
    state = st.session_state
    for key, value in state.pop("studio_tour_snapshot", {}).items():
        state[key] = value
    state["studio_tour_open"] = False


def render():
    houses = available_houses()
    st.button("← Quay lại", key="studio_tour_back", on_click=close_tour)
    if not houses:
        st.info("Chưa có tệp mô hình và mặt bằng để mở tour.")
        return
    if len(houses) > 1:
        house = st.radio(
            "Chọn căn mẫu", houses, format_func=HOUSES.__getitem__, horizontal=True,
            key="studio_tour_house",
        )
    else:
        house = houses[0]
    view = st.components.v2.component(
        "melbourne_architecture_tour",
        html=(_ASSETS / "tour.html").read_text(encoding="utf-8"),
        css=(_ASSETS / "tour.css").read_text(encoding="utf-8"),
        js=(_ASSETS / "tour.bundle.js").read_text(encoding="utf-8"),
    )
    view(data={"house": house}, key=f"studio_tour_{house}")
