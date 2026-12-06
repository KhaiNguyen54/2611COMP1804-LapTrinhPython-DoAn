"""Melbourne Studio presentation around the production Streamlit workspace."""
from pathlib import Path

import streamlit as st

import ui_architecture
import ui_tour

_STYLES = Path(__file__).parent / ".streamlit"
_BRAND = """
    <div class="mel-cover-lockup">
      <span class="mel-cover-mark" aria-hidden="true"><i></i></span>
      <div><strong>Melbourne Studio</strong><small>ĐỊNH GIÁ NHÀ Ở</small></div>
    </div>
"""


def enter_workspace():
    keep_workspace_state()
    st.session_state["studio_workspace_open"] = True


def keep_workspace_state():
    # Widget keys are normally deleted once their widgets are not rendered.
    # Keep the current view and form values when visiting the cover.
    for key in list(st.session_state):
        if key.startswith("pred_") or key in ("main_tab", "architecture_selection", "studio_tour_house"):
            st.session_state[key] = st.session_state[key]


def return_intro():
    st.session_state["studio_workspace_open"] = False


def render_intro():
    st.html(_STYLES / "studio_intro.css")
    with st.container(key="intro_shell"):
        st.html(f'<header class="mel-cover-brand">{_BRAND}<span class="mel-cover-edition">ĐỒ ÁN PYTHON</span></header>')
        with st.container(key="intro_hero"):
            left, right = st.columns([.90, 1.10], gap="large", vertical_alignment="center")
            with left.container(key="intro_copy"):
                st.html("""
                <div class="mel-cover-copy">
                  <p class="mel-cover-kicker"><i></i> MELBOURNE, ÚC</p>
                  <h1>Hiểu giá trị<br>của <em>một căn nhà.</em></h1>
                  <p class="mel-cover-lede">Ước tính giá bán theo khu vực và đặc điểm căn nhà, rồi đối chiếu với những giao dịch trong dữ liệu Melbourne.</p>
                </div>
                """)
                st.button("Vào công cụ định giá", key="intro_enter", type="primary",
                          on_click=enter_workspace, width="content")
                if ui_tour.available_houses():
                    st.button("Tham quan nhà 3D", key="intro_tour", on_click=ui_tour.open_tour,
                              width="content")
                st.html('<p class="mel-cover-disclaimer">Dữ liệu lịch sử 2016–2017 · Kết quả chỉ để tham khảo</p>')

            with right.container(key="intro_visual"):
                st.html("""
                <div class="mel-plate-top">
                  <div><small>HỒ SƠ KIẾN TRÚC</small><strong>Biệt thự sân trong</strong></div>
                  <span>MEL · 01</span>
                </div>
                """)
                ui_architecture.render_model("courtyard", "Biệt thự sân trong", key="intro_house", hero=True)
                st.html("""
                <div class="mel-plate-bottom">
                  <span><i></i> PHỐI CẢNH 3D</span><span>MINH HỌA KIẾN TRÚC</span>
                </div>
                """)
        st.html("""
        <footer class="mel-cover-footer">
          <span>01 / GIỚI THIỆU</span>
          <span>ĐỒ ÁN PYTHON &nbsp;·&nbsp; STREAMLIT</span>
        </footer>
        """)


def render_masthead():
    with st.container(key="studio_header"):
        left, right = st.columns([4, 1.6], vertical_alignment="center")
        left.html(f'<header class="mel-studio-brand">{_BRAND}</header>')
        right.button("Giới thiệu", key="studio_return", on_click=return_intro, width="stretch")


def render_prediction_heading():
    st.html("""
    <section class="studio-workspace-intro">
      <p>MELBOURNE, ÚC <span></span> 02 / DỰ ĐOÁN</p>
      <h1>Ước tính giá nhà</h1>
      <div>Thay đổi thông tin căn nhà để cập nhật giá và khoảng ước lượng.</div>
    </section>
    """)
