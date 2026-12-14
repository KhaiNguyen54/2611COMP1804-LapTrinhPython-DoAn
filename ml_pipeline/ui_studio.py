"""Melbourne Studio presentation around the production Streamlit workspace."""
from pathlib import Path

import streamlit as st

import predictor
import ui_architecture
import ui_tour

_STYLES = Path(__file__).parent / ".streamlit"
_BRAND = """
    <div class="mel-cover-lockup">
      <span class="mel-cover-mark" aria-hidden="true"><i></i></span>
      <div><strong>Melbourne Studio</strong><small>ĐỊNH GIÁ NHÀ Ở</small></div>
    </div>
"""


def enter_workspace(tab="Dự đoán"):
    keep_workspace_state()
    st.session_state["main_tab"] = tab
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
        st.html(f'<header class="mel-cover-brand">{_BRAND}<span class="mel-cover-edition">VICTORIA · ÚC</span></header>')
        with st.container(key="intro_hero"):
            left, right = st.columns([1, 1.12], gap="large", vertical_alignment="center")
            with left.container(key="intro_copy"):
                st.html("""
                <div class="mel-cover-copy">
                  <p class="mel-cover-kicker">THỊ TRƯỜNG NHÀ Ở</p>
                  <h1>Định giá nhà<br>tại <em>Melbourne</em></h1>
                  <p class="mel-cover-lede">Ước tính giá bán từ đặc điểm căn nhà và so sánh với giá trung vị trong cùng khu vực.</p>
                </div>
                """)
                with st.container(horizontal=True, gap="small"):
                    st.button("Vào công cụ định giá", key="intro_enter", type="primary",
                              on_click=enter_workspace, icon=":material/arrow_forward:", icon_position="right")
                    st.button("Phân tích dữ liệu", key="intro_analysis", on_click=enter_workspace,
                              args=("Phân tích dữ liệu",), icon=":material/monitoring:")
                st.caption("Ước tính dựa trên giao dịch năm 2016–2017, chỉ dùng để tham khảo.")
            with right.container(key="intro_visual"):
                with st.container(horizontal=True, vertical_alignment="center"):
                    st.markdown("**Nhà sân trong**")
                    if ui_tour.available_houses():
                        st.button("Tham quan nhà 3D", key="intro_tour", on_click=ui_tour.open_tour,
                                  icon=":material/view_in_ar:")
                ui_architecture.render_model("courtyard", "Nhà sân trong", key="intro_house")
        render_coverage()


def render_coverage():
    # Read the small bundled summary only. The cover also works before training.
    try:
        suburbs = predictor.load_meta()["suburbs"]
        count = sum(int(item["n_train"]) for item in suburbs)
    except (OSError, ValueError, KeyError, TypeError):
        return
    if suburbs:
        st.html(f"""
        <dl class="mel-coverage">
          <div><dt>Giao dịch dùng để huấn luyện</dt><dd>{count:,}</dd></div>
          <div><dt>Khu vực</dt><dd>{len(suburbs)}</dd></div>
          <div><dt>Giai đoạn</dt><dd>2016–2017</dd></div>
          <div><dt>Đơn vị tiền tệ</dt><dd>AUD</dd></div>
        </dl>
        """)


def render_masthead():
    with st.container(key="studio_header"):
        left, right = st.columns([4, 1.6], vertical_alignment="center")
        left.html(f'<header class="mel-studio-brand">{_BRAND}</header>')
        right.button("Giới thiệu", key="studio_return", on_click=return_intro, width="content")
