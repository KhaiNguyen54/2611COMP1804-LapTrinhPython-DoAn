"""Giao diện dự đoán giá nhà Melbourne. Chạy: streamlit run app.py"""
import json, pathlib
import numpy as np, pandas as pd, joblib
import streamlit as st
import features as F

BASE = pathlib.Path(__file__).parent
st.set_page_config(page_title="Dự đoán giá nhà Melbourne", page_icon="🏠", layout="wide")


@st.cache_resource
def load():
    try:
        pipe = joblib.load(BASE / "models" / "best_pipeline.joblib")
    except Exception:  # file .joblib tạo bởi phiên bản scikit-learn khác -> huấn luyện lại tại máy
        from train_model import train_and_save
        with st.spinner("Phiên bản scikit-learn khác bản đã lưu, đang huấn luyện lại mô hình (vài chục giây)..."):
            pipe = train_and_save()
    meta = json.load(open(BASE / "models" / "app_metadata.json", encoding="utf-8"))
    test = json.load(open(BASE / "test_results.json")) if (BASE / "test_results.json").exists() else None
    return pipe, meta, test


pipe, meta, test = load()
sub = pd.DataFrame(meta["suburbs"]).set_index("Suburb")
d = meta["defaults"]

st.title("🏠 Dự đoán giá nhà Melbourne")
st.caption("Mô hình HistGradientBoosting huấn luyện trên giao dịch 01/2016–06/2017. Giá tính bằng AUD, chỉ mang tính tham khảo.")

tab_pred, tab_info = st.tabs(["Dự đoán", "Về mô hình"])

with tab_pred:
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Thông tin căn nhà")
        suburb = st.selectbox("Suburb", sub.index.tolist(), index=sub.index.tolist().index("Richmond") if "Richmond" in sub.index else 0)
        info = sub.loc[suburb]
        c1, c2 = st.columns(2)
        ptype = c1.selectbox("Loại nhà", meta["types"], format_func=lambda t: {"h": "h — nhà riêng", "t": "t — nhà liền kề", "u": "u — căn hộ/unit"}[t])
        rooms = c2.number_input("Số phòng", 1, 10, 3)
        c3, c4 = st.columns(2)
        bath = c3.number_input("Phòng tắm", 1, 8, 1)
        car = c4.number_input("Chỗ đậu xe", 0, 10, 1)
        st.markdown("**Diện tích và năm xây** (bỏ chọn nếu không biết)")
        c5, c6, c7 = st.columns(3)
        k_land = c5.checkbox("Có diện tích đất", True); k_bld = c6.checkbox("Có diện tích xây dựng", True); k_yr = c7.checkbox("Có năm xây", True)
        land = c5.number_input("Đất (m²)", 1, 100_000, int(d["Landsize"]), disabled=not k_land)
        bld = c6.number_input("Xây dựng (m²)", 1, 10_000, int(d["BuildingArea"]), disabled=not k_bld)
        yr = c7.number_input("Năm xây", 1800, 2018, int(d["YearBuilt"]), disabled=not k_yr)
        c8, c9 = st.columns(2)
        month = c8.selectbox("Tháng bán", list(range(1, 13)), index=8)
        year = c9.number_input("Năm bán", 2016, 2030, 2017)
        with st.expander(f"Thông tin vị trí tự điền theo {suburb} (có thể chỉnh)"):
            dist = st.number_input("Khoảng cách đến trung tâm (km)", 0.0, 60.0, float(info.Distance), step=0.5)
            st.write(f"Vùng: **{info.Regionname}** · Hội đồng: **{info.CouncilArea}** · Tọa độ: {info.Lattitude:.4f}, {info.Longtitude:.4f}")

    row = pd.DataFrame([{
        "Landsize": land if k_land else np.nan, "BuildingArea": bld if k_bld else np.nan,
        "Rooms": rooms, "Bathroom": bath, "Car": car, "Distance": dist,
        "YearBuilt": yr if k_yr else np.nan, "Lattitude": info.Lattitude, "Longtitude": info.Longtitude,
        "Propertycount": info.Propertycount, "SaleMonth": month,
        "HouseAge": (year - yr) if k_yr and year >= yr else np.nan,
        "Type": ptype, "Regionname": info.Regionname, "Suburb": suburb, "CouncilArea": info.CouncilArea}])[F.FEATURES]
    pred = float(np.exp(pipe.predict(row))[0])
    lo, hi = pred * np.exp(meta["log_ratio_q"]["p10"]), pred * np.exp(meta["log_ratio_q"]["p90"])

    with right:
        st.subheader("Kết quả dự đoán")
        st.metric("Giá dự đoán", f"{pred:,.0f} AUD")
        st.write(f"Khoảng ước lượng 80%: **{lo:,.0f} – {hi:,.0f} AUD**")
        st.progress(min(max((pred - lo) / (hi - lo), 0.0), 1.0))
        med = info.median_price
        diff = (pred / med - 1) * 100
        st.write(f"Giá trung vị giao dịch tại {suburb} (dữ liệu huấn luyện): **{med:,.0f} AUD** ({diff:+.0f}% so với dự đoán)")
        if info.n_train < 10:
            st.warning(f"{suburb} chỉ có {int(info.n_train)} giao dịch trong dữ liệu huấn luyện, nên dự đoán kém chắc chắn hơn.")
        if pred > 1_500_000:
            st.info("Nhà trên 1.5 triệu AUD: mô hình thường kém chính xác hơn ở phân khúc này (ít mẫu, biến động lớn).")
        if year > 2018:
            st.info("Mô hình được huấn luyện trên dữ liệu 2016–2017, giá thị trường sau đó có thể đã thay đổi.")
        with st.expander("Dữ liệu đầu vào gửi vào mô hình"):
            st.dataframe(row.T.rename(columns={0: "Giá trị"}).astype(str))

with tab_info:
    st.subheader("Độ chính xác")
    if test:
        m = test["model"]
        a, b, c, e = st.columns(4)
        a.metric("MAE (test)", f"{m['MAE']:,.0f} AUD"); b.metric("MAPE (test)", f"{m['MAPE']:.1f}%")
        c.metric("Trong ±10%", f"{test['within_10pct']:.0f}%"); e.metric("Trong ±20%", f"{test['within_20pct']:.0f}%")
        st.caption(f"Đánh giá một lần trên {test['n_test']:,} giao dịch {test['period'][0]} → {test['period'][1]}.")
    st.markdown("""
- Khoảng ước lượng 80% lấy từ sai số trên tập validation, thực tế có thể rộng hơn (sai số test cao hơn validation).
- Mô hình chỉ nhận thông tin có sẵn khi định giá, không dùng địa chỉ hay hình thức bán.
- Nhà dưới 600 nghìn AUD có sai số tương đối cao nhất (MAPE khoảng 22% trên test).
""")
    arch = BASE / "figures" / "architecture.png"
    if arch.exists():
        st.subheader("Kiến trúc pipeline"); st.image(str(arch))
