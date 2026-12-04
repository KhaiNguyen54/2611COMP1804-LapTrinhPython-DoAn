"""Ứng dụng dự đoán và quản lý giá nhà Melbourne. Chạy: streamlit run app.py

Thành phần: dự đoán (mô hình ML) · phân tích dữ liệu · huấn luyện trên dữ liệu của bạn · quản lý nhà (MySQL) · lịch sử dự đoán (MySQL) · thông tin mô hình · tài khoản (đăng nhập, phân quyền).
Nếu chưa có MySQL, các tab dự đoán, phân tích và thông tin mô hình vẫn dùng được."""
import json
import pathlib

import streamlit as st

import analysis
import auth
import db
import predictor
import ui_architecture
import ui_auth
import ui_custom
import ui_house_scene
import ui_manage
from validation import HOUSE_LIMITS, PROPERTY_TYPES

BASE = pathlib.Path(__file__).parent
st.set_page_config(page_title="Dự đoán giá nhà Melbourne", page_icon="🏠", layout="wide")
st.html(BASE / ".streamlit" / "dashboard.css")


@st.cache_resource(show_spinner="Đang nạp mô hình (nếu phải huấn luyện lại sẽ mất vài chục giây)...")
def load_prediction():
    meta = predictor.load_meta()
    return predictor.load_model(), meta, predictor.suburb_table(meta)


@st.cache_data(show_spinner="Đang đọc dữ liệu...")
def load_data():
    return analysis.load_clean()


db_status = ui_manage.check_database()
db_ok, db_msg = db_status
user = ui_auth.current_user() if db_ok else None
ui_auth.render_sidebar(db_ok, user)

tab_names = ["Dự đoán", "Phân tích dữ liệu", "Dữ liệu của bạn", "Quản lý nhà", "Lịch sử dự đoán", "Về mô hình"]
if auth.can(user, "manage_users"):
    tab_names.append("Tài khoản")
if st.session_state.get("main_tab") not in tab_names:
    st.session_state["main_tab"] = tab_names[0]

if st.session_state["main_tab"] == tab_names[0]:
    with st.container(key="app_banner", gap=None):
        copy, visual = st.columns([1, 1.18], gap=None)
        with copy.container(key="banner_copy", gap="small"):
            st.caption("Melbourne, Úc")
            st.title("Dự đoán giá nhà Melbourne", anchor=False)
            st.markdown("Ước tính giá bán bằng AUD từ đặc điểm căn nhà và khu vực. "
                        "Kết quả mang tính tham khảo.")
            st.caption("Dữ liệu giao dịch · 01/2016–06/2017")
        with visual.container(key="banner_scene", gap=None):
            ui_house_scene.render(key="melbourne_house_scene")
else:
    with st.container(key="app_masthead", gap=None):
        st.html("""
            <header class="masthead-content">
                <h1>Dự đoán giá nhà Melbourne</h1>
                <p class="masthead-caption">Melbourne, Úc · Dữ liệu giao dịch 01/2016–06/2017</p>
            </header>
        """)

tab = st.radio("Mục", tab_names, horizontal=True, key="main_tab", label_visibility="collapsed", width="stretch")

if tab != "Dự đoán":
    for key in st.session_state:
        if key.startswith("pred_"):
            st.session_state[key] = st.session_state[key]

# ------------------------------------------------------------------ dự đoán
def render_prediction(user, db_ok, db_msg):
    try:
        pipe, meta, sub = load_prediction()
    except Exception as exc:
        st.error(f"Không nạp được mô hình Melbourne ({type(exc).__name__}: {exc}). Kiểm tra tệp và chạy python train_model.py để tạo lại.")
        return
    defaults = meta["defaults"]
    left, right = st.container(key="prediction_workspace").columns([1.15, 1], gap="medium")
    with left.container(key="prediction_form", border=True):
        st.subheader("Thông tin căn nhà")
        names = sub.index.tolist()
        suburb = st.selectbox("Suburb", names, index=names.index("Richmond") if "Richmond" in names else 0, key="pred_suburb")
        info = sub.loc[suburb]
        c1, c2 = st.columns(2)
        ptype = c1.selectbox("Loại nhà", list(PROPERTY_TYPES), format_func=PROPERTY_TYPES.get, key="pred_type")
        rooms = c2.number_input("Số phòng", *predictor.PRED_ROOMS, 3, key="pred_rooms",
                                help="Khoảng đầu vào của mô hình dự đoán Melbourne.")
        c3, c4 = st.columns(2)
        bath = c3.number_input("Phòng tắm", *predictor.PRED_BATHROOM, 1, key="pred_bath")
        car = c4.number_input("Chỗ đậu xe", *predictor.PRED_CAR, 1, key="pred_car")
        with st.container(key="prediction_property", gap="small"):
            st.markdown("### Diện tích và năm xây")
            st.caption("Bỏ chọn những thông tin chưa biết.")
            c5, c6, c7 = st.columns(3)
            k_land = c5.checkbox("Có diện tích đất", True, key="pred_has_land")
            k_bld = c6.checkbox("Có diện tích xây dựng", True, key="pred_has_area")
            k_yr = c7.checkbox("Có năm xây", True, key="pred_has_year")
            land = c5.number_input("Đất (m²)", 1, HOUSE_LIMITS["landsize"][1], int(defaults["Landsize"]),
                                   disabled=not k_land, key="pred_land")
            bld = c6.number_input("Xây dựng (m²)", 1, HOUSE_LIMITS["building_area"][1], int(defaults["BuildingArea"]),
                                  disabled=not k_bld, key="pred_area")
            yr = c7.number_input("Năm xây", *predictor.PRED_BUILD_YEAR, int(defaults["YearBuilt"]),
                                 disabled=not k_yr, key="pred_year_built",
                                 help="Khoảng đầu vào của mô hình. Năm xây phải trước hoặc bằng năm bán.")
        with st.container(key="prediction_sale", gap="small"):
            st.markdown("### Thời điểm bán")
            c8, c9 = st.columns(2)
            month = c8.selectbox("Tháng bán", list(range(1, 13)), index=8, key="pred_sale_month")
            year = c9.number_input("Năm bán", *predictor.PRED_SALE_YEAR, 2017, key="pred_sale_year")
        with st.expander(f"Thông tin vị trí tự điền theo {suburb} (có thể chỉnh)"):
            dist = st.number_input("Khoảng cách đến trung tâm (km)", *predictor.PRED_DISTANCE,
                                   float(info.Distance), step=0.5, key=f"pred_distance_{suburb}")
            st.write(f"Vùng: **{info.Regionname}** · Hội đồng: **{info.CouncilArea}** · Tọa độ: {info.Lattitude:.4f}, {info.Longtitude:.4f}")

    result_card = right.container(key="prediction_result", border=True)
    result_card.subheader("Kết quả dự đoán")
    try:
        row = predictor.build_row(meta, suburb=suburb, ptype=ptype, rooms=rooms, bathroom=bath, car=car,
                                  landsize=land if k_land else None, building_area=bld if k_bld else None,
                                  year_built=yr if k_yr else None, sale_month=month, sale_year=year, distance=dist)
    except ValueError as exc:
        result_card.error(str(exc))
        return
    pred, lo, hi = predictor.predict(pipe, meta, row)

    with result_card:
        with st.container(key="prediction_summary", gap="small"):
            st.metric("Giá dự đoán", f"{pred:,.0f} AUD")
            position = min(max((pred - lo) / (hi - lo), 0.0), 1.0) if hi > lo else 0.5
            st.html(f"""
                <div class="valuation-range">
                    <div class="valuation-range-title">Khoảng ước lượng 80%</div>
                    <div class="valuation-range-track" aria-hidden="true">
                        <span style="left: {position:.2%}"></span>
                    </div>
                    <dl class="valuation-range-bounds">
                        <div><dt>Cận dưới</dt><dd>{lo:,.0f} AUD</dd></div>
                        <div><dt>Cận trên</dt><dd>{hi:,.0f} AUD</dd></div>
                    </dl>
                </div>
            """)
        with st.container(key="prediction_context", gap="small"):
            med = info.median_price
            st.markdown(f"### Giá trung vị tại {suburb}")
            st.markdown(f"**{med:,.0f} AUD** · {int(info.n_train):,} giao dịch trong tập huấn luyện")
            st.caption(f"Giá dự đoán chênh {(pred / med - 1) * 100:+.0f}% so với giá trung vị.")
        if info.n_train < 10:
            st.warning(f"{suburb} chỉ có {int(info.n_train)} giao dịch trong dữ liệu huấn luyện, nên dự đoán kém chắc chắn hơn.")
        if pred > 1_500_000:
            st.info("Nhà trên 1.5 triệu AUD: mô hình thường kém chính xác hơn ở phân khúc này (ít mẫu, biến động lớn).")
        if year > 2018:
            st.info("Mô hình được huấn luyện trên dữ liệu 2016–2017, giá thị trường sau đó có thể đã thay đổi.")

        can_save = db_ok and auth.can(user, "save_prediction")
        if st.button("Lưu vào lịch sử dự đoán", type="primary", disabled=not can_save,
                     help=None if can_save else (db_msg or "Đăng nhập để lưu lịch sử dự đoán.")):
            try:
                pid = db.add_prediction({
                    "user_id": user["user_id"], "suburb": suburb, "property_type": ptype, "rooms": int(rooms), "bathroom": int(bath), "car": int(car),
                    "distance": float(dist), "landsize": int(land) if k_land else None,
                    "building_area": int(bld) if k_bld else None, "year_built": int(yr) if k_yr else None,
                    "sale_month": int(month), "sale_year": int(year), "predicted_price": pred, "price_low": lo,
                    "price_high": hi, "model_version": getattr(pipe, "model_version", "unknown")})
                st.success(f"Đã lưu lượt dự đoán mã {pid}.")
            except db.DBError as e:
                st.error(f"Lỗi CSDL: {e}")
        if not db_ok:
            st.caption("Chưa kết nối MySQL nên chưa lưu được lịch sử: " + db_msg)
        elif user is None:
            st.caption("Đăng nhập hoặc đăng ký ở thanh bên trái để lưu lịch sử dự đoán.")
        with st.expander("Dữ liệu đầu vào gửi vào mô hình"):
            st.dataframe(row.T.rename(columns={0: "Giá trị"}).astype(str))

if tab == "Dự đoán":
    with st.expander("Mẫu 3D", key="architecture_gallery", on_change="rerun") as gallery:
        if gallery.open:
            ui_architecture.render()
    render_prediction(user, db_ok, db_msg)

# ------------------------------------------------------------------ phân tích
elif tab == "Phân tích dữ liệu":
    from matplotlib import pyplot as plt

    df = load_data()
    ov = analysis.overview(df)
    st.subheader("Tổng quan dữ liệu")
    with st.container(key="analysis_summary"):
        a, b, c, d_ = st.columns(4)
        a.metric("Số giao dịch", f"{ov['rows']:,}", border=True)
        b.metric("Số suburb", f"{ov['suburbs']:,}", border=True)
        c.metric("Giá trung vị", f"{ov['median_price']:,.0f} AUD", border=True)
        d_.metric("Giai đoạn", f"{ov['date_min']:%m/%Y} – {ov['date_max']:%m/%Y}", border=True)
        st.caption("Tỉ lệ thiếu sau làm sạch: " + ", ".join(f"{k} {v}%" for k, v in ov["missing_pct"].items()))
    st.subheader("Biểu đồ")
    with st.container(key="analysis_figures"):
        for start in range(0, len(analysis.FIGURES), 2):
            figures = analysis.FIGURES[start:start + 2]
            for i, (column, (_, fn)) in enumerate(zip(st.columns(len(figures)), figures), start):
                fig = fn(df)
                try:
                    column.container(key=f"analysis_chart_{i}", border=True).pyplot(fig)
                finally:
                    plt.close(fig)
    with st.container(key="analysis_notes", border=True):
        st.subheader("Nhận xét từ dữ liệu")
        for line in analysis.insights(df):
            st.markdown("- " + line)
    st.subheader("Bảng thống kê (groupby)")
    t1, t2, t3 = st.tabs(["Theo loại nhà", "Theo vùng", "Theo khoảng cách"])
    t1.dataframe(analysis.stats_by(df, "Type"))
    t2.dataframe(analysis.stats_by(df, "Regionname"))
    t3.dataframe(analysis.stats_by_distance(df))

# ------------------------------------------------------------------ dữ liệu giá bất kỳ do người dùng tải lên
elif tab == "Dữ liệu của bạn":
    ui_custom.render(user)

# ------------------------------------------------------------------ cơ sở dữ liệu
elif tab == "Quản lý nhà":
    with st.container(key="workspace_houses", border=True):
        ui_manage.render_houses(user, db_status)
elif tab == "Lịch sử dự đoán":
    with st.container(key="workspace_history", border=True):
        ui_manage.render_history(user, db_status)

# ------------------------------------------------------------------ tài khoản (chỉ quản trị)
elif tab == "Tài khoản":
    with st.container(key="workspace_accounts", border=True):
        ui_auth.render_accounts(user)

# ------------------------------------------------------------------ thông tin mô hình
elif tab == "Về mô hình":
    test_file = BASE / "test_results.json"
    test = json.loads(test_file.read_text(encoding="utf-8")) if test_file.exists() else None
    st.subheader("Độ chính xác")
    if test:
        m = test["model"]
        with st.container(key="model_summary"):
            a, b, c, e = st.columns(4)
            a.metric("MAE (test)", f"{m['MAE']:,.0f} AUD", border=True)
            b.metric("MAPE (test)", f"{m['MAPE']:.1f}%", border=True)
            c.metric("Trong ±10%", f"{test['within_10pct']:.0f}%", border=True)
            e.metric("Trong ±20%", f"{test['within_20pct']:.0f}%", border=True)
        st.caption(f"Đánh giá một lần trên {test['n_test']:,} giao dịch {test['period'][0]} → {test['period'][1]} (mô hình gốc).")
    st.markdown("""
- Khoảng ước lượng 80% lấy từ sai số trên tập validation, thực tế có thể rộng hơn (sai số test cao hơn validation).
- Mô hình chỉ nhận thông tin có sẵn khi định giá, không dùng địa chỉ hay hình thức bán.
""")
    if test and test.get("by_band"):
        band, (_, mape) = max(test["by_band"].items(), key=lambda item: item[1][1])
        st.write(f"Nhóm giá {band} AUD có MAPE cao nhất trên tập test ({mape:.1f}%).")
    arch = BASE / "figures" / "architecture.png"
    if arch.exists():
        st.subheader("Kiến trúc pipeline")
        st.image(str(arch))
