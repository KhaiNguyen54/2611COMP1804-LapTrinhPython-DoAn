"""Independent, illustrative architecture gallery; never reads predictor state."""
from pathlib import Path

import streamlit as st


SCENES = {
    "courtyard": "Nhà sân trong",
    "victorian": "Nhà phố Victorian",
    "weatherboard": "Nhà gỗ có hiên",
    "midcentury": "Bungalow mái cánh bướm",
    "duplex": "Nhà song lập đương đại",
    "walkup": "Chung cư thấp tầng",
    "loft": "Xưởng gạch cải tạo",
    "tower": "Tháp căn hộ",
    "mixed-use": "Tòa nhà hỗn hợp",
}
ASSETS = Path(__file__).parent / "static" / "architecture"

_view = st.components.v2.component(
    "melbourne_architecture_gallery",
    html="""
        <div class="architecture-stage" role="group" aria-label="Trình xem công trình">
          <img class="architecture-image" alt="" width="1024" height="854">
          <canvas hidden tabindex="0" aria-label="Mô hình 3D, dùng phím mũi tên để xoay"></canvas>
        </div>
        <div class="architecture-controls">
          <button type="button" data-open>Xem mô hình 3D</button>
          <button type="button" data-action="left" aria-label="Xoay trái" hidden>←</button>
          <button type="button" data-action="right" aria-label="Xoay phải" hidden>→</button>
          <button type="button" data-action="in" aria-label="Phóng to" hidden>+</button>
          <button type="button" data-action="out" aria-label="Thu nhỏ" hidden>−</button>
          <button type="button" data-action="home" hidden>Về góc đầu</button>
        </div>
        <p class="architecture-status" role="status" aria-live="polite"></p>
    """,
    css="""
        :host { display:block; min-width:0; }
        [hidden] { display:none !important; }
        .architecture-stage { position:relative; isolation:isolate; width:100%; aspect-ratio:1.28;
            max-height:33rem; overflow:hidden; background:#d6ccbb; border-radius:.7rem; }
        .architecture-stage[data-model="courtyard"] { aspect-ratio: 1220 / 700; max-height: none; }
        .architecture-image, canvas { position:absolute; inset:0; display:block; width:100%; height:100%; }
        .architecture-image { object-fit:contain; }
        canvas { touch-action:pan-y; cursor:grab; }
        canvas:active { cursor:grabbing; }
        .architecture-controls { display:flex; gap:.4rem; flex-wrap:wrap; margin:.75rem 0 0; }
        button { border:1px solid #7b8275; border-radius:.48rem; background:#f4f1e8; color:#223b31;
            padding:.44rem .67rem; min-height:2.5rem; font:inherit; font-weight:600; cursor:pointer; }
        button:hover { background:#e9e9dc; }
        button:disabled { cursor:progress; opacity:.63; }
        button:focus-visible, canvas:focus-visible { outline:3px solid #b28143; outline-offset:2px; }
        .architecture-status:empty { display:none; }
        .architecture-status { margin:.4rem 0 0; font-size:.85rem; min-height:1.15rem; }
    """,
    js=(ASSETS / "viewer.bundle.js").read_text(encoding="utf-8"),
)


def render_model(model, name, *, key):
    _view(data={"model": model, "name": name}, key=key)


def render():
    st.header("Thư viện kiến trúc 3D", anchor=False)
    model = st.selectbox("Chọn mẫu kiến trúc", list(SCENES), format_func=SCENES.__getitem__, key="architecture_selection")
    render_model(model, SCENES[model], key=f"architecture_{model}")
