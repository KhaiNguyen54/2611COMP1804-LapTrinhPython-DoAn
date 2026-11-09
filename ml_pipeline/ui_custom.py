"""Tab Streamlit: tải dữ liệu giá bất kỳ, huấn luyện, xem sai số, dự đoán đơn lẻ và hàng loạt."""
import datetime as dt
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

import auth
import automl

SAMPLE = pathlib.Path(__file__).parent.parent / "data" / "melb_data.csv"
S = "custom"  # tiền tố khóa session_state


def _get(k, default=None):
    return st.session_state.get(f"{S}_{k}", default)


def _set(k, v):
    st.session_state[f"{S}_{k}"] = v


def _fmt(v, kind="money"):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else (f"{v:,.0f}" if kind == "money" else f"{v:.3f}")


def render(user=None):
    st.subheader("Huấn luyện và dự đoán trên dữ liệu giá của bạn")
    st.caption("Tải một tệp CSV bất kỳ có cột giá (nhà, xe, sản phẩm…). Ứng dụng tự làm sạch, chia dữ liệu đúng cách, "
               "huấn luyện nhiều mô hình, báo sai số trung thực rồi cho bạn dự đoán.")
    _step_data()
    df = _get("df")
    if df is not None:
        _step_config(df)
    m = _get("model")          # đọc lại sau khi có thể vừa huấn luyện xong hoặc vừa nạp mô hình đã lưu
    if m is not None:
        _step_results(m)
        _step_predict(m)
    _saved_models(user)


# ------------------------------------------------------------------ 1. dữ liệu
def _step_data():
    c1, c2 = st.columns([3, 1])
    up = c1.file_uploader("Tệp CSV", type=["csv", "txt"], key=f"{S}_upload")
    if up is not None and _get("name") != up.name:
        try:
            _set("df", automl.read_csv_bytes(up.getvalue())); _set("name", up.name); _set("model", None)
        except ValueError as e:
            st.error(str(e))
    c2.write(""); c2.write("")
    if c2.button("Dùng dữ liệu mẫu", key=f"{S}_use_sample", help="3,000 giao dịch nhà Melbourne ngẫu nhiên"):
        _set("df", pd.read_csv(SAMPLE).sample(3000, random_state=0).reset_index(drop=True))
        _set("name", "melb_data (mẫu 3,000 dòng)"); _set("model", None)
    df = _get("df")
    if df is not None:
        st.success(f"Đã nạp **{_get('name')}**: {len(df):,} dòng × {df.shape[1]} cột.")
        with st.expander("Xem dữ liệu và thông tin các cột"):
            st.dataframe(df.head(20))
            st.dataframe(automl.column_profile(df), hide_index=True)


# ------------------------------------------------------------------ 2. cấu hình và huấn luyện
def _step_config(df):
    st.markdown("### 1. Chọn cột cần dự đoán")
    targets = automl.suggest_target(df)
    if not targets:
        st.error("Không tìm thấy cột số nào để làm cột giá. Kiểm tra lại tệp.")
        return
    c1, c2 = st.columns(2)
    target = c1.selectbox("Cột giá (cần dự đoán)", targets, key=f"{S}_target")
    time_cols = [c for c in automl.detect_time_columns(df) if c != target]
    time_col = c2.selectbox("Cột ngày bán (để chia theo thời gian)", [None] + time_cols,
                            index=1 if time_cols else 0, format_func=lambda c: "Không dùng (chia ngẫu nhiên)" if c is None else c,
                            key=f"{S}_time")
    if time_cols and time_col is None:
        st.warning("Dữ liệu có cột ngày. Chia ngẫu nhiên có thể cho sai số đẹp hơn thực tế khi dự đoán tương lai.")
    others = [c for c in df.columns if c != target]
    drop = st.multiselect("Cột muốn bỏ (tùy chọn). Ứng dụng đã tự loại cột mã, địa chỉ, hằng số, cột trùng giá.", others,
                          key=f"{S}_drop")
    if st.button("Huấn luyện mô hình", type="primary", key=f"{S}_train"):
        with st.spinner("Đang làm sạch, chia dữ liệu và huấn luyện 3 mô hình + baseline..."):
            try:
                _set("model", automl.train(df, target, time_col, drop))
            except ValueError as e:
                _set("model", None)
                st.error(str(e))


# ------------------------------------------------------------------ 3. kết quả
def _step_results(m):
    meta = m.meta
    st.markdown("### 2. Kết quả huấn luyện")
    t, tb = meta["test"]["model"], meta["test"]["baseline"]
    a, b, c, d = st.columns(4)
    a.metric("Mô hình tốt nhất", meta["best_model"])
    b.metric("Sai số trung bình (MAE, test)", _fmt(t["MAE"]), delta=f"-{(1 - t['MAE'] / tb['MAE']) * 100:.0f}% so với baseline",
             delta_color="normal")
    c.metric("Sai số %, (MAPE, test)", f"{t['MAPE']:.1f}%")
    d.metric("R² (test)", _fmt(t["R2"], "r2"))
    st.caption(f"{meta['n_rows']:,} dòng: train {meta['n_train']:,} · validation {meta['n_val']:,} · test {meta['n_test']:,} "
               f"(chia {meta['split']}). Test chỉ chấm một lần cho mô hình đã chọn trên validation.")
    for w in meta["warnings"]:
        st.warning(w)

    ev = m.evaluation
    cols = st.columns(2)
    if ev:
        f, ax = plt.subplots(figsize=(5.5, 3.8))
        ax.scatter(ev["y_test"], ev["p_test"], s=6, alpha=.4)
        lim = [min(ev["y_test"].min(), ev["p_test"].min()), max(ev["y_test"].max(), ev["p_test"].max())]
        ax.plot(lim, lim, "r--"); ax.set_xlabel("Giá thật"); ax.set_ylabel("Giá dự đoán"); ax.set_title("Dự đoán vs thực tế (test)")
        f.tight_layout(); cols[0].pyplot(f); plt.close(f)
        f, ax = plt.subplots(figsize=(5.5, 3.8))
        res = ev["p_test"] - ev["y_test"]
        lo, hi = np.quantile(res, [0.01, 0.99])
        ax.hist(res, bins=60, range=(lo, hi)); ax.axvline(0, color="r"); ax.set_xlabel("Sai số (dự đoán − thật)")
        ax.set_ylabel("Số dòng"); ax.set_title("Phân phối sai số (test)")
        f.tight_layout(); cols[1].pyplot(f); plt.close(f)
    cols = st.columns(2)
    names = list(meta["val"]); mae = [meta["val"][n]["MAE"] for n in names]
    f, ax = plt.subplots(figsize=(5.5, 3.8))
    bars = ax.barh(names, mae, color=["#999" if n.startswith("Baseline") else ("#c0504d" if n == meta["best_model"] else "#4f81bd") for n in names])
    ax.bar_label(bars, fmt="%.0f"); ax.set_xlabel("MAE trên validation (thấp hơn là tốt hơn)"); ax.set_title("So sánh mô hình")
    f.tight_layout(); cols[0].pyplot(f); plt.close(f)
    imp = meta["importance"][::-1]
    f, ax = plt.subplots(figsize=(5.5, 3.8))
    ax.barh([a for a, _ in imp], [b for _, b in imp], color="#4f81bd")
    ax.set_xlabel("Mức tăng sai số khi xáo trộn cột"); ax.set_title("Cột quan trọng nhất (validation)")
    f.tight_layout(); cols[1].pyplot(f); plt.close(f)

    with st.expander("Bảng sai số các mô hình (validation) và những gì đã làm sạch"):
        st.dataframe(pd.DataFrame(meta["val"]).T.round(3))
        st.dataframe(pd.DataFrame(meta["rules"], columns=["Quy tắc đã áp dụng", "Số dòng/cột ảnh hưởng"]), hide_index=True)


# ------------------------------------------------------------------ 4. dự đoán
def _step_predict(m):
    st.markdown("### 3. Dự đoán")
    one, many = st.tabs(["Một dòng", "Cả tệp CSV"])
    with one:
        _predict_one(m)
    with many:
        _predict_batch(m)


def _predict_one(m):
    schema = m.meta["schema"]
    blank = st.multiselect("Cột chưa biết giá trị (để trống)", list(schema), key=f"{S}_blank")
    vals, cols = {}, st.columns(3)
    for i, (c, s) in enumerate(schema.items()):
        box = cols[i % 3]
        if c in blank:
            vals[c] = None
            box.caption(f"{c}: (để trống)")
        elif s["kind"] == "number":
            vals[c] = box.number_input(c, value=float(s["median"]), key=f"{S}_in_{c}")
        elif s["kind"] == "category":
            vals[c] = box.selectbox(c, s["choices"] or [""], key=f"{S}_in_{c}")
        else:
            vals[c] = box.date_input(c, dt.date.today(), key=f"{S}_in_{c}")
    out = automl.predict_df(m, pd.DataFrame([vals])).iloc[0]
    st.metric(f"Giá dự đoán ({m.meta['target']})", _fmt(out["du_doan"]))
    st.write(f"Khoảng ước lượng 80%: **{_fmt(out['can_duoi'])} – {_fmt(out['can_tren'])}** "
             "(lấy từ sai số trên validation, thực tế có thể rộng hơn).")


def _predict_batch(m):
    up = st.file_uploader("Tệp CSV cần dự đoán (cùng tên cột; không cần cột giá)", type=["csv", "txt"], key=f"{S}_batch")
    if up is None:
        return
    try:
        raw = automl.read_csv_bytes(up.getvalue())
    except ValueError as e:
        st.error(str(e)); return
    miss = automl.missing_columns(m, raw)
    if miss:
        st.warning("Tệp thiếu các cột: " + ", ".join(miss) + ". Các cột này sẽ coi như chưa biết, độ chính xác giảm.")
    res = pd.concat([raw, automl.predict_df(m, raw).round(0)], axis=1)
    st.dataframe(res.head(200))
    st.download_button("Tải kết quả (CSV)", res.to_csv(index=False).encode("utf-8-sig"), "du_doan.csv", "text/csv",
                       key=f"{S}_download")


# ------------------------------------------------------------------ 5. lưu / nạp
def _saved_models(user=None):
    with st.expander("Lưu và nạp lại mô hình"):
        m = _get("model")
        if m is not None and not auth.can(user, "save_model"):
            st.caption("Đăng nhập (thanh bên trái) để lưu mô hình. Bạn vẫn dự đoán được bằng mô hình vừa huấn luyện.")
        elif m is not None:
            name = st.text_input("Đặt tên để lưu mô hình đang có", key=f"{S}_savename", max_chars=40)
            if st.button("Lưu mô hình", key=f"{S}_save"):
                try:
                    st.success(f"Đã lưu mô hình '{automl.save(m, name)}'.")
                except (ValueError, OSError) as e:
                    st.error(str(e))
        saved = automl.list_saved()
        if not saved:
            st.caption("Chưa có mô hình nào được lưu.")
            return
        st.dataframe(pd.DataFrame(saved).rename(columns={"name": "Tên", "target": "Cột giá", "trained_at": "Huấn luyện lúc", "mae": "MAE (test)"}),
                     hide_index=True)
        pick = st.selectbox("Nạp mô hình", [s["name"] for s in saved], key=f"{S}_pick")
        if st.button("Nạp để dự đoán", key=f"{S}_load"):
            try:
                _set("model", automl.load(pick))
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"Không nạp được mô hình (có thể do khác phiên bản scikit-learn): {e}")
