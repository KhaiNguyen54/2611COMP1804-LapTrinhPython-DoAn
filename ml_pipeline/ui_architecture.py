"""Independent, illustrative architecture gallery; never reads predictor state."""
from pathlib import Path

import streamlit as st


SCENES = {
    "courtyard": ("Nhà sân trong", "Biệt thự", "Mái chữ L có dãy cửa lấy sáng, kính cao, sân lát đá và 15 lam gỗ chuyển động."),
    "victorian": ("Nhà phố Victorian", "Nhà phố", "Cặp nhà hẹp với gờ phào, ban công sắt và ống khói."),
    "weatherboard": ("Nhà gỗ có hiên", "Nhà riêng", "Ván ngang, mái đầu hồi và hiên có cột trang trí."),
    "midcentury": ("Bungalow mái cánh bướm", "Nhà riêng", "Mái thấp dốc vào giữa, tường gạch và hiên đậu xe."),
    "duplex": ("Nhà song lập đương đại", "Nhà phố", "Hai khối gạch và ván ốp, mái lệch và lam đứng."),
    "walkup": ("Chung cư thấp tầng", "Chung cư", "Ba tầng, ban công nhô và nhịp cửa sổ đều."),
    "loft": ("Xưởng gạch cải tạo", "Cải tạo công nghiệp", "Mái răng cưa, cửa thép cao và tường gạch nung."),
    "tower": ("Tháp căn hộ", "Chung cư", "Khối đế bán lẻ, sáu tầng căn hộ và ban công viền kính."),
    "mixed-use": ("Tòa nhà hỗn hợp", "Tòa nhà", "Tầng trệt thương mại, khối văn phòng giật cấp và vườn tầng."),
}
LIGHT_NOTES = {
    "courtyard": "Nắng lọc qua cây, tường ốp đá sáng, bồn cây ven bậc và nội thất nhìn qua kính.",
    "victorian": "Bóng hàng rào sắt đổ trên vỉa hè, nền xanh rêu.",
    "weatherboard": "Nắng ấm trên hiên, hàng rào trắng và hộp thư đúc.",
    "midcentury": "Nắng muộn trên nền đất nung, thấy hai giếng trời trên mái.",
    "duplex": "Nền xanh tím nhạt làm nổi mái lệch, lam và ô kính.",
    "walkup": "Ánh sáng xiên nhấn bóng ban công, có thêm sân thượng trồng cây.",
    "loft": "Gạch nung tương phản với nền xám than, các ô lấy sáng chạy dọc mái.",
    "tower": "Nền lam lạnh, viền ban công kim loại và pin mặt trời trên mái.",
    "mixed-use": "Nền xanh sương, bóng mái hắt và bồn cây dọc tầng trệt.",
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
          <button type="button" data-play hidden>Phát lam gỗ</button>
          <label class="architecture-light" hidden>Ánh sáng
            <select data-light aria-label="Ánh sáng">
              <option value="sample">Theo mẫu</option>
              <option value="sunset">Nắng chiều</option>
              <option value="dusk">Chạng vạng</option>
            </select>
          </label>
        </div>
        <p class="architecture-status" role="status" aria-live="polite"></p>
    """,
    css="""
        :host { display:block; min-width:0; }
        [hidden] { display:none !important; }
        .architecture-stage { position:relative; width:100%; aspect-ratio:1.28;
            max-height:33rem; overflow:hidden; background:#d6ccbb; border-radius:.7rem; }
        .architecture-image, canvas { position:absolute; inset:0; width:100%; height:100%; object-fit:contain; }
        .architecture-stage[data-hero="true"] { aspect-ratio:1.28; max-height:none; }
        canvas { touch-action:pan-y; cursor:grab; }
        canvas:active { cursor:grabbing; }
        .architecture-controls { display:flex; gap:.4rem; flex-wrap:wrap; margin:.75rem 0 0; }
        button { border:1px solid #7b8275; border-radius:.48rem; background:#f4f1e8; color:#223b31;
            padding:.44rem .67rem; min-height:2.5rem; font:inherit; font-weight:600; cursor:pointer; }
        button:hover { background:#e9e9dc; }
        button:disabled { cursor:progress; opacity:.63; }
        button:focus-visible, canvas:focus-visible { outline:3px solid #b28143; outline-offset:2px; }
        .architecture-light { display:flex; flex-wrap:wrap; align-items:center; gap:.42rem; font-size:.86rem; }
        .architecture-light select { min-height:2.5rem; padding:.3rem .55rem; border-radius:.48rem;
            border:1px solid #829082; color:#243b32; background:#f4f1e8; font:inherit; max-width:100%; }
        .architecture-light select:focus-visible { outline:3px solid #b28143; outline-offset:2px; }
        .architecture-status { margin:.4rem 0 0; font-size:.85rem; min-height:1.15rem; }
    """,
    js=(ASSETS / "viewer.bundle.js").read_text(encoding="utf-8"),
)


def render_model(model, name, *, key, hero=False):
    """Show the render first; the mesh downloads only on explicit interaction."""
    return _view(data={"model": model, "name": name, "hero": hero}, key=key)


def render():
    st.header("Thư viện kiến trúc 3D", anchor=False)
    st.caption("Các công trình minh họa tự dựng, không đại diện cho căn nhà trong dữ liệu và không làm thay đổi kết quả định giá.")
    model = st.radio("Chọn mẫu kiến trúc", list(SCENES), format_func=lambda item: SCENES[item][0], horizontal=True, key="architecture_selection")
    name, kind, description = SCENES[model]
    main, aside = st.columns([2.15, 1], gap="large")
    with main:
        render_model(model, name, key=f"architecture_{model}")
    with aside:
        st.caption(kind)
        st.subheader(name, anchor=False)
        st.write(description)
        st.caption(LIGHT_NOTES[model])
        st.caption("Ảnh render hiện trước. Chỉ tải mô hình khi bạn bấm xem 3D.")
