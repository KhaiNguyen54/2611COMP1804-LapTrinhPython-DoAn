"""Tab Streamlit: tải dữ liệu giá bất kỳ, huấn luyện, xem sai số, dự đoán đơn lẻ và hàng loạt."""
import datetime as dt
import pathlib
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np
import pandas as pd
from sklearn.exceptions import InconsistentVersionWarning
import streamlit as st

import auth
import automl
import online
import training_job

SAMPLE = pathlib.Path(__file__).parent.parent / "data" / "melb_data.csv"
S = "custom"  # tiền tố khóa session_state


def _get(k, default=None):
    return st.session_state.get(f"{S}_{k}", default)


def _set(k, v):
    st.session_state[f"{S}_{k}"] = v


def sync_owner(user):
    owner = user["user_id"] if user else None
    previous_owner = _get("workspace_owner", object())
    if previous_owner == owner:
        return
    # Khách có thể đăng nhập để lưu kết quả đã làm trong tab hiện tại.
    if previous_owner is not None:
        upload_generation = _get("upload_generation", -1) + 1
        _discard_job()
        for key in list(st.session_state):
            if key.startswith(f"{S}_"):
                del st.session_state[key]
        _set("upload_generation", upload_generation)
    _set("workspace_owner", owner)


def _set_model(model, owner=None):
    _set("model", model)
    _set("model_owner", owner)
    _set("batch_result", None)


def _fmt(v, kind="money"):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else (f"{v:,.0f}" if kind == "money" else f"{v:.3f}")


def render(user=None):
    owner_id = _get("model_owner")
    if owner_id is not None and (user is None or user["user_id"] != owner_id):
        _set_model(None)
    st.subheader("Dữ liệu của bạn")
    st.caption("Huấn luyện mô hình từ dữ liệu giá và dự đoán cho từng bản ghi hoặc cả tệp.")
    try:
        with st.container(key="custom_panel_source", border=True):
            st.subheader("Nạp dữ liệu")
            _step_data(user)
        df = _get("df")
        if df is not None:
            with st.container(key="custom_panel_config", border=True):
                _step_config(df, user)
    except ValueError as exc:
        st.error(str(exc))
    if error := st.session_state.pop(f"{S}_training_error", None):
        st.error(error)
    m = _get("model")          # đọc lại sau khi có thể vừa huấn luyện xong hoặc vừa nạp mô hình đã lưu
    if m is not None:
        with st.container(key="custom_panel_results", border=True):
            _step_results(m)
        with st.container(key="custom_panel_predict", border=True):
            _step_predict(m)
    _saved_models(user)


# ------------------------------------------------------------------ 1. dữ liệu
def _discard_job():
    job = _get("job")
    if job:
        training_job.cancel(job[0])
    _set("job", None)


def _set_dataset(df, name, source=None):
    _discard_job()
    _set("df", df)
    _set("name", name)
    _set("source", source)
    _set("upload_error", None)
    _set_model(None)


def _on_upload():
    _set("upload_error", None)
    up = _get(f"upload_{_get('upload_generation', 0)}")
    if up is not None:
        try:
            df = automl.read_csv_bytes(up.getvalue(), encoding=_get("encoding"), sep=_get("separator"),
                                        decimal=_get("decimal"))
            _set_dataset(df, up.name)
        except ValueError as e:
            _set_dataset(None, None)
            _set("upload_error", str(e))


def _step_data(user=None):
    c1, c2 = st.columns([3, 1])
    c1.file_uploader("Tệp CSV", type=["csv", "txt"], key=f"{S}_upload_{_get('upload_generation', 0)}", on_change=_on_upload)
    with c1.expander("Tùy chọn CSV"):
        a, b, c = st.columns(3)
        a.selectbox("Mã hóa tệp CSV", list(automl.CSV_ENCODINGS), format_func=automl.CSV_ENCODINGS.get,
                    key=f"{S}_encoding", on_change=_on_upload)
        b.selectbox("Dấu tách cột", list(automl.CSV_SEPARATORS), format_func=automl.CSV_SEPARATORS.get,
                    key=f"{S}_separator", on_change=_on_upload)
        c.selectbox("Dấu thập phân", list(automl.CSV_DECIMALS), format_func=automl.CSV_DECIMALS.get,
                    key=f"{S}_decimal", on_change=_on_upload)
    c2.write("")
    c2.write("")
    if c2.button("Dùng dữ liệu mẫu", key=f"{S}_use_sample", help="3,000 giao dịch nhà Melbourne ngẫu nhiên"):
        sample = pd.read_csv(SAMPLE).sample(3000, random_state=0).reset_index(drop=True)
        _set_dataset(sample, "melb_data (mẫu 3,000 dòng)")
    _online_box(user)
    if error := _get("upload_error"):
        st.error(error)
    df = _get("df")
    if df is not None:
        st.success(f"Đã nạp **{_get('name')}**: {len(df):,} dòng × {df.shape[1]} cột.")
        src = _get("source")
        if src:
            st.caption(f"Nguồn trực tuyến: {src['url']} · giấy phép: {src.get('license') or 'không ghi'} · lấy lúc {src['at']}. "
                       + (src.get("note") or "") + " Hãy kiểm tra điều kiện sử dụng của nguồn trước khi dùng cho mục đích khác.")
        with st.expander("Xem dữ liệu và thông tin các cột"):
            st.dataframe(df.head(20))
            st.dataframe(automl.column_profile(df), hide_index=True)


@st.cache_data(ttl=600, show_spinner=False, max_entries=8)
def _cached_url(url):
    return online.load_url(url)


@st.cache_data(ttl=600, show_spinner=False, max_entries=8)
def _cached_search(base, query):
    return online.ckan_search(base, query)


def _set_online(df, name, url, license_="", note=""):
    _set_dataset(df, name, {"url": url, "license": license_, "note": note,
                            "at": dt.datetime.now().strftime("%d/%m/%Y %H:%M")})


def _online_box(user):
    with st.expander("Lấy dữ liệu từ Internet (đường dẫn CSV/JSON hoặc cổng dữ liệu mở)"):
        if not auth.can(user, "fetch_online"):
            st.caption("Chỉ quản trị viên có thể tải dữ liệu từ Internet. Bạn có thể tải lên tệp CSV từ máy.")
            return
        by_url, by_portal = st.tabs(["Từ đường dẫn", "Tìm trên cổng dữ liệu mở (CKAN)"])
        with by_url:
            url = st.text_input("Đường dẫn trực tiếp tới tệp CSV hoặc JSON", key=f"{S}_url", placeholder="https://...")
            if st.button("Tải dữ liệu", key=f"{S}_fetch"):
                try:
                    with st.spinner("Đang tải..."):
                        df = _cached_url(url.strip())
                    _set_online(df, url.strip().rsplit("/", 1)[-1][:60] or "du_lieu_truc_tuyen", url.strip())
                except online.OnlineError as e:
                    st.error(str(e))
        with by_portal:
            _portal_search()


def _portal_search():
    names = list(online.CKAN_PORTALS) + ["Địa chỉ CKAN khác"]
    choice = st.selectbox("Cổng dữ liệu", names, key=f"{S}_portal")
    base = online.CKAN_PORTALS.get(choice) or st.text_input("Địa chỉ gốc của cổng CKAN", key=f"{S}_portal_url",
                                                            placeholder="https://data.example.gov")
    query = st.text_input("Từ khóa tìm bộ dữ liệu", key=f"{S}_ckan_q", placeholder="house price")
    if st.button("Tìm", key=f"{S}_ckan_search"):
        try:
            with st.spinner("Đang tìm..."):
                _set("ckan_results", {"base": base, "found": _cached_search(base, query)})
        except online.OnlineError as e:
            _set("ckan_results", None)
            st.error(str(e))
    res = _get("ckan_results")
    if not res:
        return
    if not res["found"]:
        st.info("Không có bộ dữ liệu nào có tài nguyên CSV/JSON khớp từ khóa. Thử từ khóa khác.")
        return
    found = res["found"]
    i = st.selectbox("Bộ dữ liệu", range(len(found)), key=f"{S}_ckan_pick",
                     format_func=lambda k: f"{found[k]['title']} ({found[k]['organization'] or 'không rõ cơ quan'})")
    d = found[i]
    st.caption(f"Giấy phép: {d['license']} · {d['url']}" + (f"\n\n{d['notes']}" if d["notes"] else ""))
    j = st.selectbox("Tệp/tài nguyên", range(len(d["resources"])), key=f"{S}_ckan_res",
                     format_func=lambda k: f"{d['resources'][k]['name']} [{d['resources'][k]['format']}]")
    if st.button("Nạp tài nguyên này", key=f"{S}_ckan_load"):
        try:
            with st.spinner("Đang nạp..."):
                df, note = online.ckan_load_resource(res["base"], d["resources"][j])
            _set_online(df, d["title"][:60], d["url"], d["license"], note)
        except online.OnlineError as e:
            st.error(str(e))


# ------------------------------------------------------------------ 2. cấu hình và huấn luyện
def _step_config(df, user):
    st.subheader("Cấu hình huấn luyện")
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
    owner = user["user_id"] if user else None
    job = _get("job")
    if job and job[1] != owner:
        _discard_job()
        job = None
    if st.button("Huấn luyện mô hình", type="primary", disabled=bool(job), key=f"{S}_train"):
        job = (training_job.submit(df, target, time_col, drop, owner_id=owner), owner)
        _set("job", job)
        _set_model(None)
    if job:
        _training_status()


@st.fragment(run_every=2)
def _training_status():
    job = _get("job")
    if not job:
        return
    future, owner = job
    status = training_job.job_status(future)
    if status["state"] == "queued":
        st.info(f"Đang chờ huấn luyện. Vị trí trong hàng đợi: {status['position']}.")
        if st.button("Hủy tác vụ đang chờ", key=f"{S}_cancel_training"):
            if training_job.cancel(future):
                _set("job", None)
                st.rerun()
            st.info("Tác vụ đã chuyển trạng thái. Hệ thống sẽ tự cập nhật.")
        return
    if status["state"] == "running":
        st.info("Đang huấn luyện mô hình. Bạn có thể chuyển tab.")
        return
    _set("job", None)
    if status["state"] == "cancelled":
        st.rerun()
    try:
        _set_model(future.result(), owner)
    except (ValueError, OSError) as exc:
        _set("training_error", str(exc))
    st.rerun()


# ------------------------------------------------------------------ 3. kết quả
def _step_results(m):
    meta = m.meta
    st.subheader("Kết quả huấn luyện")
    t, tb = meta["test"]["model"], meta["test"]["baseline"]
    a, b, c, d = st.columns(4)
    a.metric("Mô hình tốt nhất", meta["best_model"], border=True)
    delta = f"{(t['MAE'] / tb['MAE'] - 1) * 100:+.0f}% so với baseline" if tb["MAE"] else None
    b.metric("Sai số trung bình (MAE, test)", _fmt(t["MAE"]), delta=delta, delta_color="inverse", border=True)
    c.metric("Sai số %, (MAPE, test)", f"{t['MAPE']:.1f}%", border=True)
    d.metric("R² (test)", _fmt(t["R2"], "r2"), border=True)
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
        ax.plot(lim, lim, "r--")
        ax.set_xlabel("Giá thật")
        ax.set_ylabel("Giá dự đoán")
        ax.set_title("Dự đoán vs thực tế (test)")
        f.tight_layout()
        cols[0].pyplot(f)
        plt.close(f)
        f, ax = plt.subplots(figsize=(5.5, 3.8))
        res = ev["p_test"] - ev["y_test"]
        lo, hi = np.quantile(res, [0.01, 0.99])
        ax.hist(res, bins=60, range=(lo, hi))
        ax.axvline(0, color="r")
        ax.set_xlabel("Sai số (dự đoán − thật)")
        ax.set_ylabel("Số dòng")
        ax.set_title("Phân phối sai số (test)")
        f.tight_layout()
        cols[1].pyplot(f)
        plt.close(f)
    cols = st.columns(2)
    names = list(meta["val"])
    mae = [meta["val"][n]["MAE"] for n in names]
    f, ax = plt.subplots(figsize=(5.5, 3.8))
    bars = ax.barh(names, mae, color=["#999" if n.startswith("Baseline") else ("#c0504d" if n == meta["best_model"] else "#4f81bd") for n in names])
    # Số trên thanh có dấu phân cách nghìn, chừa chỗ bên phải để không bị cắt; trục x tính theo nghìn AUD, ít vạch để nhãn không dính nhau
    ax.bar_label(bars, labels=[f"{v:,.0f}" for v in mae], padding=4)
    ax.set_xlim(0, max(mae) * 1.22)
    ax.xaxis.set_major_locator(MaxNLocator(4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:,.0f}"))
    ax.set_xlabel("MAE trên validation (nghìn AUD, thấp hơn là tốt hơn)")
    ax.set_title("So sánh mô hình")
    f.tight_layout()
    cols[0].pyplot(f)
    plt.close(f)
    imp = meta["importance"][::-1]
    f, ax = plt.subplots(figsize=(5.5, 3.8))
    ax.barh([a for a, _ in imp], [b for _, b in imp], color="#4f81bd")
    ax.set_xlabel("Mức tăng sai số khi xáo trộn cột")
    ax.set_title("Cột quan trọng nhất (validation)")
    f.tight_layout()
    cols[1].pyplot(f)
    plt.close(f)

    with st.expander("Bảng sai số các mô hình (validation) và những gì đã làm sạch"):
        st.dataframe(pd.DataFrame(meta["val"]).T.round(3))
        st.dataframe(pd.DataFrame(meta["rules"], columns=["Quy tắc đã áp dụng", "Số dòng/cột ảnh hưởng"]), hide_index=True)


# ------------------------------------------------------------------ 4. dự đoán
def _step_predict(m):
    st.subheader("Dự đoán từ mô hình")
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
    prediction = automl.predict_df(m, pd.DataFrame([vals]))
    for note in prediction.attrs.get("input_notes", {}).get(0, ()):
        (st.error if note.startswith("Lỗi") else st.warning)(note)
    out = prediction.iloc[0]
    if pd.isna(out["du_doan"]):
        return
    st.metric(f"Giá dự đoán ({m.meta['target']})", _fmt(out["du_doan"]))
    st.write(f"Khoảng ước lượng 80%: **{_fmt(out['can_duoi'])} – {_fmt(out['can_tren'])}** "
             "(lấy từ sai số trên validation, thực tế có thể rộng hơn).")


def _spreadsheet_text(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
    ):
        if not re.fullmatch(r"[+-]?[0-9]+(?:[.,][0-9]+)?(?:[eE][+-]?[0-9]+)?", value):
            return "'" + value
    return value


def _batch_csv(result):
    export = result.copy()
    for c in export.select_dtypes(include=["object", "string"]).columns:
        export[c] = export[c].map(_spreadsheet_text)
    export.columns = export.columns.map(_spreadsheet_text)
    return export.to_csv(index=False).encode("utf-8-sig")


def _predict_batch(m):
    c1, c2 = st.columns(2)
    encoding = c1.selectbox("Mã hóa tệp dự đoán", list(automl.CSV_ENCODINGS), format_func=automl.CSV_ENCODINGS.get,
                            key=f"{S}_batch_encoding")
    separator = c2.selectbox("Dấu tách cột tệp dự đoán", list(automl.CSV_SEPARATORS), format_func=automl.CSV_SEPARATORS.get,
                             key=f"{S}_batch_separator")
    up = st.file_uploader("Tệp CSV cần dự đoán (cùng tên cột; không cần cột giá)", type=["csv", "txt"],
                          key=f"{S}_batch_{_get('upload_generation', 0)}",
                          help="Dùng dấu thập phân giống lúc huấn luyện. Ô để trống được coi là chưa biết.")
    if up is None:
        _set("batch_result", None)
        return
    cached = _get("batch_result")
    cache_key = (up.file_id, encoding, separator)
    if cached is None or cached[0] != cache_key or cached[1] is not m:
        _set("batch_result", None)
        try:
            raw = automl.read_csv_bytes(up.getvalue(), min_columns=1, text_columns=m.spec["numeric_in"],
                                        encoding=encoding, sep=separator)
            miss = automl.missing_columns(m, raw)
            predictions = automl.predict_df(m, raw)
            notes = predictions.attrs.pop("input_notes", {})
            annotated = pd.DataFrame(index=raw.index)
            if notes:
                annotated["dong_du_lieu"] = np.arange(1, len(raw) + 1)
                annotated["kiem_tra_du_lieu"] = [" · ".join(notes.get(i, ())) for i in range(len(raw))]
            taken = set(predictions.columns) | set(annotated.columns)
            source_columns = []
            for column in raw.columns:
                while column in taken:
                    column = f"goc_{column}"
                source_columns.append(column)
                taken.add(column)
            res = pd.concat([raw.set_axis(source_columns, axis=1), predictions.round(0), annotated], axis=1)
        except ValueError as e:
            st.error(str(e))
            return
        flagged = res.iloc[sorted(notes)[:200]].copy() if notes else None
        cached = (cache_key, m, miss, res.head(200).copy(), _batch_csv(res), flagged, len(notes))
        _set("batch_result", cached)
    _, _, miss, preview, download, flagged, count = cached
    if miss:
        st.warning("Tệp thiếu các cột: " + ", ".join(miss) + ". Các cột này sẽ coi như chưa biết, độ chính xác giảm.")
    if count:
        st.warning(f"Có {count:,} dòng cần kiểm tra. Dòng có lỗi sẽ để trống kết quả. "
                   "Xem chi tiết theo dòng và cột trong bảng hoặc tệp tải xuống.")
        with st.expander("Dòng có lỗi hoặc cảnh báo", expanded=True):
            st.dataframe(flagged[["dong_du_lieu", "kiem_tra_du_lieu"]], hide_index=True)
    st.dataframe(preview)
    st.download_button("Tải kết quả (CSV)", download, "du_doan.csv", "text/csv",
                       key=f"{S}_download")


# ------------------------------------------------------------------ 5. lưu / nạp
def _saved_models(user=None):
    with st.expander("Lưu và nạp lại mô hình"):
        m = _get("model")
        if not auth.can(user, "save_model"):
            st.caption("Đăng nhập (thanh bên trái) để lưu mô hình và nạp lại mô hình của bạn.")
            return
        owner_id = user["user_id"]
        if m is not None:
            name = st.text_input("Đặt tên để lưu mô hình đang có", key=f"{S}_savename", max_chars=40)
            existing = automl.existing_model_key(name, owner_id=owner_id)
            generation = _get("overwrite_generation", 0)
            overwrite = bool(existing) and st.checkbox(
                f"Xác nhận ghi đè mô hình có mã {existing}", key=f"{S}_overwrite_{owner_id}_{existing}_{generation}"
            )
            if st.button("Lưu mô hình", key=f"{S}_save", disabled=bool(existing) and not overwrite):
                try:
                    automl.save(m, name, owner_id=owner_id, overwrite=overwrite)
                    _set("model_owner", owner_id)
                    if overwrite:
                        _set("overwrite_generation", generation + 1)
                    st.success(f"Đã lưu mô hình '{name.strip()}'.")
                except (ValueError, OSError) as e:
                    st.error(str(e))
        saved = automl.list_saved(owner_id=owner_id)
        if not saved:
            st.caption("Chưa có mô hình nào được lưu.")
            return
        st.dataframe(pd.DataFrame(saved).drop(columns="name").rename(
            columns={"display_name": "Tên", "target": "Cột giá", "trained_at": "Huấn luyện lúc", "mae": "MAE (test)"}),
                     hide_index=True)
        titles = {s["name"]: s["display_name"] for s in saved}
        pick = st.selectbox("Nạp mô hình", list(titles), format_func=titles.get, key=f"{S}_pick")
        if st.button("Nạp để dự đoán", key=f"{S}_load"):
            try:
                _set_model(automl.load(pick, owner_id=owner_id), owner_id)
                _discard_job()
                st.rerun()
            except InconsistentVersionWarning:
                st.error("Mô hình được lưu bằng phiên bản scikit-learn khác. Hãy huấn luyện và lưu lại mô hình.")
            except FileNotFoundError:
                st.error("Tệp mô hình không còn trong kho. Hãy chọn lại mô hình.")
            except ValueError as exc:
                st.error(str(exc))
            except (OSError, ImportError, AttributeError) as exc:
                st.error(f"Không nạp được mô hình: {exc}")
        if st.checkbox(f"Xác nhận xóa mô hình {titles[pick]}", key=f"delete_model_{owner_id}_{pick}"):
            if st.button("Xóa mô hình đã lưu"):
                try:
                    automl.delete_saved(pick, owner_id=owner_id)
                    st.rerun()
                except OSError as exc:
                    st.error(str(exc))
