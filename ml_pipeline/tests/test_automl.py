"""Kiểm thử bộ huấn luyện cho dữ liệu giá bất kỳ (automl.py), gồm các bài chống rò rỉ."""
import warnings
from threading import Event
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
from sklearn.exceptions import InconsistentVersionWarning

import automl as A


def make_df(n=700, seed=1, price_fmt=None):
    """Dữ liệu giả có cấu trúc đã biết: giá = 60k·phòng + 2.5k·diện tích + hiệu ứng suburb + nhiễu."""
    r = np.random.default_rng(seed)
    rooms = r.integers(1, 6, n)
    area = r.uniform(30, 300, n).round(1)
    typ = r.choice(["house", "unit", "town"], n)
    suburb = r.choice([f"S{i}" for i in range(30)], n)
    eff = {f"S{i}": r.normal(0, 40_000) for i in range(30)}
    price = 60_000 * rooms + 2_500 * area + np.array([eff[s] for s in suburb]) + (typ == "house") * 80_000 + r.normal(0, 25_000, n) + 100_000
    date = pd.Timestamp("2016-01-01") + pd.to_timedelta(r.integers(0, 700, n), unit="D")
    df = pd.DataFrame({"id": np.arange(n), "address": [f"{i} Some Street {r.integers(1e6)}" for i in range(n)],
                       "rooms": rooms, "area": area, "type": typ, "suburb": suburb,
                       "sold": date.strftime("%d/%m/%Y"), "const": 1, "price": price.round(0)})
    df.loc[r.choice(n, 70, replace=False), "area"] = np.nan
    if price_fmt:
        df["price"] = df["price"].map(price_fmt)
    return df


@pytest.fixture(scope="module")
def df():
    return make_df()


@pytest.fixture(scope="module")
def model(df):
    return A.train(df, "price", time_col="sold")


# ---------------------------------------------------------------- đọc và nhận diện
@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_doc_csv_nhieu_dau_phan_cach(sep):
    text = sep.join(["a", "b", "c"]) + "\n" + "\n".join(sep.join(map(str, [i, i * 2, "x"])) for i in range(5))
    out = A.read_csv_bytes(("﻿" + text).encode("utf-8"))
    assert list(out.columns) == ["a", "b", "c"] and len(out) == 5


def test_doc_csv_loi_ro_rang():
    with pytest.raises(ValueError):
        A.read_csv_bytes(b"")
    with pytest.raises(ValueError):
        A.read_csv_bytes(b"chi_mot_cot\n1\n2\n")
    assert list(A.read_csv_bytes(b"rooms\n1\n2\n", min_columns=1)) == ["rooms"]
    with pytest.raises(ValueError, match="tên cột trùng"):
        A.read_csv_bytes(b"price, price ,rooms\n1,2,3\n")


def test_csv_nhan_utf16_va_cho_chon_ma_hoa_windows():
    value = "khu_vuc;gia\nlì;1200\n"
    for encoding, choice in (("utf-16", None), ("cp1252", "cp1252")):
        assert A.read_csv_bytes(value.encode(encoding), encoding=choice).iloc[0].tolist() == ["lì", 1200]
    with pytest.raises(ValueError, match="Không xác định được mã hóa"):
        A.read_csv_bytes(value.encode("cp1252"))
    with pytest.raises(ValueError, match="số ô"):
        A.read_csv_bytes(b"a,b\n1,2\n3,4,5\n")


def test_gioi_han_cot_va_cot_gia_hang_so(df, monkeypatch):
    monkeypatch.setattr(A, "MAX_COLUMNS", 2)
    with pytest.raises(ValueError, match="tối đa 2 cột"):
        A.read_csv_bytes(b"a;b;c\n1;2;3")
    with pytest.raises(ValueError, match="tối đa 2 cột"):
        A.prepare(df, "price")
    with pytest.raises(ValueError, match="hai mức giá"):
        A.prepare(df[["area", "price"]].assign(price=100000), "price")


def test_doc_so_am_ke_toan_va_chu_so_a_rap():
    assert A._parse_numeric(pd.Series(["(5)", "١٢", "۱۲", "١٢٫٥"])).tolist() == [-5, 12, 12, 12.5]


def test_ty_le_chia_tap_khong_hop_le():
    with pytest.raises(ValueError, match="Tỷ lệ chia tập"):
        A.split_indices(100, frac=(0.8, 0.4))


def test_goi_y_cot_gia_va_cot_ngay(df):
    assert A.suggest_target(df)[0] == "price"
    assert A.detect_time_columns(df) == ["sold"]


def test_nhan_dien_ngay_dd_mm_yyyy():
    s = pd.Series(["25/12/2016", "13/01/2017", "02/03/2017", "30/04/2017"] * 5)
    parsed, dayfirst = A._parse_dates(s)
    assert dayfirst is True and parsed.iloc[0].month == 12 and parsed.iloc[0].day == 25


def test_ngay_iso_va_ngay_truoc_thang_cho_cung_dac_trung():
    spec = {"date_in": {"sold": True}, "numeric_in": [], "category_in": [], "features": ["sold__thang", "sold__thu"]}
    for values in (["2017-04-05", "05/04/2017"], ["05/04/2017", "2017-04-05"]):
        assert A._derive(pd.DataFrame({"sold": values}), spec).values.tolist() == [[4, 2], [4, 2]]


def test_ep_so_tu_chuoi_co_dau_phay():
    s = pd.Series(["1,250,000", "$900,000", " 750000 ", None])
    out = A._to_numeric(s)
    assert out.iloc[0] == 1_250_000 and out.iloc[1] == 900_000 and out.iloc[2] == 750_000
    assert A._to_numeric(pd.Series(["a", "b", "c"])) is None


# ---------------------------------------------------------------- làm sạch
def test_prepare_loai_cot_khong_dung_duoc_va_bao_cao(df):
    p = A.prepare(df.assign(gia_copy=df["price"] * 1.0), "price", "sold")
    assert set(p.spec["numeric_in"]) == {"rooms", "area"} and p.spec["category_in"] == ["type", "suburb"]
    text = " ".join(r[0] for r in p.rules)
    for col in ("id", "address", "const", "gia_copy"):
        assert f"'{col}'" in text, col
    assert any("rò rỉ" in w for w in p.warnings)
    assert "sold__thang" in p.X.columns and "sold" not in p.X.columns


def test_prepare_dong_loi_bi_bo_va_dem_dung(df):
    bad = pd.concat([df, df.head(10)], ignore_index=True)           # thêm 10 bản sao của 10 dòng đầu
    bad.loc[[0, 1, 2], "price"] = np.nan                            # 3 dòng gốc thiếu giá -> 3 bản sao tương ứng không còn dòng để trùng
    p = A.prepare(bad, "price", "sold")
    rules = dict((r[0], r[1]) for r in p.rules)
    assert rules["Bỏ dòng thiếu hoặc không hợp lệ ở cột giá"] == 3
    assert any(v == 7 for k, v in rules.items() if "trùng lặp" in k)   # chỉ 7 bản sao còn trùng thật
    assert len(p.X) == len(bad) - 3 - 7


def test_prepare_tu_choi_dau_vao_sai(df):
    with pytest.raises(ValueError, match="không phải số"):
        A.prepare(df, "type")
    with pytest.raises(ValueError, match="Không có cột"):
        A.prepare(df, "khong_co")
    with pytest.raises(ValueError, match="ít nhất"):
        A.prepare(df.head(20), "price")
    with pytest.raises(ValueError):
        A.prepare(df[["price"]], "price")                           # không còn đặc trưng


def test_gia_dang_chuoi_co_dau_phay_van_hoc_duoc():
    d = make_df(price_fmt=lambda v: f"{v:,.0f}")
    m = A.train(d, "price", "sold")
    assert m.meta["test"]["model"]["R2"] > 0.5


def test_gia_lech_phai_dung_log_va_du_doan_duong():
    d = make_df()
    d["price"] = np.exp(d["price"] / 150_000)                       # lệch phải mạnh
    m = A.train(d, "price", "sold")
    assert m.meta["log_target"] is True
    assert (A.predict_df(m, d.head(50))["du_doan"] > 0).all()


# ---------------------------------------------------------------- chia dữ liệu
def test_chia_theo_thoi_gian_khong_nhin_thay_tuong_lai(df):
    p = A.prepare(df, "price", "sold")
    tr, va, te = A.split_indices(len(p.X), p.dates)
    d = p.dates.reset_index(drop=True)
    assert d.iloc[tr].max() < d.iloc[va].min() and d.iloc[va].max() < d.iloc[te].min()
    assert len(tr) + len(va) + len(te) == len(p.X)
    assert 0.6 < len(tr) / len(p.X) < 0.8
    with pytest.raises(ValueError, match="Không đủ mốc ngày"):
        A.split_indices(len(d), pd.Series(d.iloc[0], index=d.index))


def test_chia_ngau_nhien_roi_nhau_va_lap_lai_duoc():
    a = A.split_indices(500, None, seed=3)
    b = A.split_indices(500, None, seed=3)
    assert all((x == y).all() for x, y in zip(a, b))
    assert len(set(a[0]) | set(a[1]) | set(a[2])) == 500


# ---------------------------------------------------------------- huấn luyện và đánh giá
def test_mo_hinh_thang_baseline_ro_rang_tren_test(model):
    t = model.meta["test"]
    assert t["model"]["MAE"] < 0.5 * t["baseline"]["MAE"] and t["model"]["R2"] > 0.8
    assert set(model.meta["val"]) >= {"Baseline (luôn đoán trung vị)", "Ridge (đơn giản)", "Random Forest", "Gradient Boosting"}
    assert model.meta["best_model"] in model.meta["val"] and model.meta["split"] == "theo thời gian"
    assert model.meta["n_train"] + model.meta["n_val"] + model.meta["n_test"] == model.meta["n_rows"]


def test_mo_hinh_chon_theo_validation(model):
    val = {k: v["MAE"] for k, v in model.meta["val"].items() if not k.startswith("Baseline")}
    assert model.meta["best_model"] == min(val, key=val.get)


def test_khoang_sai_so_hop_ly(model, df):
    out = A.predict_df(model, df)
    assert (out["can_duoi"] <= out["du_doan"]).all() and (out["du_doan"] <= out["can_tren"]).all()
    ev = model.evaluation
    iv = model.meta["interval"]
    lo, hi = ev["p_test"] + iv["q10"], ev["p_test"] + iv["q90"]
    coverage = ((ev["y_test"] >= lo) & (ev["y_test"] <= hi)).mean()
    assert coverage > 0.6                                            # danh định 80%


def test_tai_lap_cung_seed(df):
    a, b = A.train(df, "price", "sold", seed=5), A.train(df, "price", "sold", seed=5)
    assert a.meta["test"]["model"]["MAE"] == pytest.approx(b.meta["test"]["model"]["MAE"])


def test_chi_so_dung_cong_thuc():
    m = A.metrics([100, 200, 300], [110, 190, 330])
    assert m["MAE"] == pytest.approx(50 / 3) and m["MAPE"] == pytest.approx((0.1 + 0.05 + 0.1) / 3 * 100)
    assert m["R2"] == pytest.approx(1 - 1100 / 20000)


# ---------------------------------------------------------------- chống rò rỉ
def test_thay_nhan_test_khong_doi_dac_trung_hay_bien_doi_gia():
    d = make_df()
    d["price"] = np.exp(d["price"] / 150_000)
    d["gia_copy"] = d["price"]
    p = A.prepare(d, "price", "sold")
    changed = d.copy()
    changed.loc[p.indices[2], "price"] = 0
    q = A.prepare(changed, "price", "sold")
    assert p.spec == q.spec and "gia_copy" not in q.spec["features"]
    assert p.log_target and q.log_target


def test_canary_du_lieu_nhieu_thuan_tuy_khong_duoc_du_doan_duoc():
    """Giá độc lập hoàn toàn với mọi cột (kể cả cột mã). Nếu pipeline rò rỉ thì R² test sẽ cao bất thường."""
    r = np.random.default_rng(7)
    n = 600
    d = pd.DataFrame({"id": np.arange(n), "x1": r.normal(size=n), "x2": r.normal(size=n),
                      "cat": r.choice(list("abcdefghij"), n), "price": r.uniform(100_000, 900_000, n)})
    for tc in (None,):
        m = A.train(d, "price", tc)
        assert m.meta["test"]["model"]["R2"] < 0.1
        assert any("baseline" in w or "Chia ngẫu nhiên" in w for w in m.meta["warnings"])


def test_canary_theo_thoi_gian_cung_khong_ro_ri():
    r = np.random.default_rng(8)
    n = 600
    d = pd.DataFrame({"when": pd.Timestamp("2017-01-01") + pd.to_timedelta(np.arange(n), unit="D"),
                      "x": r.normal(size=n), "c": r.choice(list("abcde"), n), "price": r.uniform(1e5, 9e5, n)})
    m = A.train(d, "price", "when")
    assert m.meta["test"]["model"]["R2"] < 0.1


def test_nho_hon_nguong_canh_bao_du_lieu_nho():
    m = A.train(make_df(n=200), "price", "sold")
    assert any("Dữ liệu nhỏ" in w for w in m.meta["warnings"])


def test_canh_bao_khi_co_ngay_nhung_chia_ngau_nhien(df):
    m = A.train(df, "price", None)
    assert any("cột ngày" in w for w in m.meta["warnings"]) and m.meta["split"] == "ngẫu nhiên"


# ---------------------------------------------------------------- dự đoán
def test_du_doan_chiu_duoc_gia_tri_la_va_thieu(model, df):
    odd = df.head(6).copy()
    odd.loc[odd.index[0], "type"] = "loại chưa từng thấy"
    odd.loc[odd.index[1], "suburb"] = "Suburb lạ"
    odd.loc[odd.index[2], "area"] = np.nan
    odd.loc[odd.index[3], "sold"] = "không phải ngày"
    odd = odd.drop(columns=["rooms"])                                # thiếu hẳn một cột
    assert A.missing_columns(model, odd) == ["rooms"]
    out = A.predict_df(model, odd)
    assert out.index.equals(odd.index)
    assert out.iloc[3].isna().all()
    assert np.isfinite(out.drop(odd.index[3]).values).all()
    messages = out.attrs["input_notes"]
    assert all("danh mục chưa gặp" in messages[i][0] for i in (0, 1))
    assert "'sold'" in messages[3][0]


def test_du_doan_chan_so_loi_va_canh_bao_ngoai_khoang(model):
    raw = pd.DataFrame({"rooms": ["abc", "1e300", "12", "3", " "]}, index=[5, 3, 7, 1, 9])
    out = A.predict_df(model, raw)
    assert out.index.equals(raw.index)
    assert out.iloc[:2].isna().all().all()
    assert np.isfinite(out.iloc[2:].values).all()
    notes = out.attrs["input_notes"]
    assert all("'rooms'" in notes[i][0] and notes[i][0].startswith("Lỗi") for i in (0, 1))
    assert "ngoài khoảng" in notes[2][0]
    assert set(notes) == {0, 1, 2}


def test_du_doan_khong_can_cot_gia(model, df):
    out = A.predict_df(model, df.drop(columns=["price"]).head(5))
    assert len(out) == 5 and (out["du_doan"] > 0).all()


# ---------------------------------------------------------------- lưu / nạp
def test_ten_cot_ngay_khong_ghi_de_len_cot_goc(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MODEL_DIR", tmp_path)
    df = pd.DataFrame({"price": range(60), "sale": pd.date_range("2024-01-01", periods=60),
                       "sale__thang": [10, 20, 30] * 20, "sale__thang_": [40, 50] * 30})
    model = A.train(df, "price", "sale")
    month, _ = model.spec["date_features"]["sale"]
    assert month not in df.columns and len(set(model.spec["features"])) == len(model.spec["features"])

    row = df.drop(columns="price").iloc[[0]].copy()
    features = A._derive(row, model.spec)
    assert features.iloc[0][["sale__thang", "sale__thang_", month]].tolist() == [10, 40, 1]
    before = A.predict_df(model, row)
    assert before["du_doan"].notna().all()
    key = A.save(model, "date-overlap", owner_id=1)
    loaded = A.load(key, owner_id=1)
    pd.testing.assert_frame_equal(A.predict_df(loaded, row), before)

    row["sale"] = "bad-date"
    invalid = A.predict_df(loaded, row)
    assert invalid["du_doan"].isna().all() and "ngày không hợp lệ" in invalid.attrs["input_notes"][0][0]


def test_luu_nap_cho_ket_qua_giong_het(model, df, tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MODEL_DIR", tmp_path)
    slug = A.save(model, "Mô Hình Thử 1", owner_id=1)
    assert slug == "mo_hinh_thu_1"
    saved = A.list_saved(owner_id=1)[0]
    assert saved["name"] == slug and saved["display_name"] == "Mô Hình Thử 1"
    back = A.load(slug, owner_id=1)
    pd.testing.assert_frame_equal(A.predict_df(model, df.head(20)), A.predict_df(back, df.head(20)))
    assert A.list_saved(owner_id=2) == []
    with pytest.raises(FileNotFoundError):
        A.load(slug, owner_id=2)
    legacy_spec = dict(model.spec)
    legacy_spec.pop("date_features")
    other = A.TrainedModel(model.pipeline, legacy_spec, dict(model.meta, target="other"), {})
    A.save(other, slug, owner_id=2)
    legacy = A.load(slug, owner_id=2)
    assert legacy.meta["target"] == "other"
    pd.testing.assert_frame_equal(A.predict_df(model, df.head(20)), A.predict_df(legacy, df.head(20)))
    assert A.load(slug, owner_id=1).meta["target"] == model.meta["target"]

    def fail_dump(_, artifact):
        artifact.write(b"partial")
        raise OSError("Lỗi ghi tệp")

    monkeypatch.setattr(A.joblib, "dump", fail_dump)
    with pytest.raises(OSError, match="Lỗi ghi tệp"):
        A.save(other, slug, owner_id=1, overwrite=True)
    assert A.load(slug, owner_id=1).meta["target"] == model.meta["target"]


@pytest.mark.parametrize("members", [
    None,
    {"model.joblib": b""},
    {"meta.json": "{}"},
    {"meta.json": "{", "model.joblib": b""},
    {"meta.json": "{}", "model.joblib": b""},
])
def test_nap_mo_hinh_hong_bao_loi_ro_rang(tmp_path, monkeypatch, members):
    monkeypatch.setattr(A, "MODEL_DIR", tmp_path)
    path = tmp_path / "1" / "mo_hinh.zip"
    path.parent.mkdir()
    if members is None:
        path.write_bytes(b"not a zip file")
    else:
        with ZipFile(path, "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data)
    with pytest.raises(ValueError, match="Tệp mô hình bị hỏng hoặc không đúng định dạng"):
        A.load("mo_hinh", owner_id=1)


def test_nap_mo_hinh_khac_phien_ban_giu_canh_bao_rieng(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MODEL_DIR", tmp_path)
    path = tmp_path / "1" / "mo_hinh.zip"
    path.parent.mkdir()
    with ZipFile(path, "w") as archive:
        archive.writestr("meta.json", "{}")
        archive.writestr("model.joblib", b"")

    def load_different_version(_):
        warnings.warn(InconsistentVersionWarning(
            estimator_name="Ridge", current_sklearn_version="2.0", original_sklearn_version="1.0",
        ))

    monkeypatch.setattr(A.joblib, "load", load_different_version)
    with pytest.raises(InconsistentVersionWarning):
        A.load("mo_hinh", owner_id=1)


def test_ten_mo_hinh_khong_thoat_thu_muc(model, tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MODEL_DIR", tmp_path / "user")
    slug = A.save(model, "../../etc/passwd", owner_id=1)
    assert "/" not in slug and "." not in slug and (tmp_path / "user" / "1" / f"{slug}.zip").exists()
    with pytest.raises(ValueError):
        A.save(model, "!!!", owner_id=1)
    with pytest.raises(FileNotFoundError):
        A.load("khong_ton_tai", owner_id=1)


def test_decimal_comma_csv_and_inference():
    df = A.read_csv_bytes(b'value;cat\n1,5;x\n2,25;y\n3,75;z')
    values = A._parse_numeric(df["value"])
    assert values.tolist() == [1.5, 2.25, 3.75]
    spec = dict(numeric_in=["value"], decimals={"value": values.attrs["decimal"]},
                category_in=[], date_in={}, features=["value"])
    assert A._derive(pd.DataFrame({"value": ["1,234"]}), spec).iloc[0, 0] == 1.234
    for token in ["1.234,56", "1,234.56"]:
        assert A._parse_numeric(pd.Series([token])).iloc[0] == 1234.56
    with pytest.raises(ValueError, match="chuẩn hóa"):
        A._parse_numeric(pd.Series(["1,234"]))


def test_csv_khong_ep_kieu_so_co_dau_cham_mo_ho():
    raw = A.read_csv_bytes(b"price;rooms\n1.200;3\n2.300;4\n")
    assert raw["price"].tolist() == ["1.200", "2.300"]
    with pytest.raises(ValueError, match="dấu phân cách số chưa rõ"):
        A._parse_numeric(raw["price"])
    with_decimal_comma = A.read_csv_bytes(b"price;rooms\n1.200;3\n1.234,56;4\n")
    assert A._parse_numeric(with_decimal_comma["price"]).tolist() == [1200, 1234.56]


def test_so_sai_dinh_dang_bao_loi_hoac_ghi_nhan(df):
    with pytest.raises(ValueError, match="1,2,3"):
        A._parse_numeric(pd.Series(["1,5", "1.234,56", "1.200", "1,2,3"]))
    raw = df.copy()
    raw["rooms"] = raw["rooms"].astype("string")
    raw.loc[0, "rooms"] = "1,2,3"
    prepared = A.prepare(raw, "price")
    assert pd.isna(prepared.X.loc[0, "rooms"])
    assert any("sai định dạng" in note and "'rooms'" in note and count == 1 for note, count in prepared.rules)


def test_csv_gioi_han_dung_150_cot():
    def csv_with_columns(n):
        return (",".join(f"c{i}" for i in range(n)) + "\n" + ",".join(["1"] * n)).encode()

    assert A.read_csv_bytes(csv_with_columns(150)).shape == (1, 150)
    with pytest.raises(ValueError, match="tối đa 150 cột"):
        A.read_csv_bytes(csv_with_columns(151))


def test_huan_luyen_lay_mau_khi_qua_tran_dong(monkeypatch):
    assert A.MAX_ROWS == 200_000
    monkeypatch.setattr(A, "MAX_ROWS", 70)
    prepared = A.prepare(make_df(100), "price")
    assert len(prepared.X) == 70
    assert ("Lấy ngẫu nhiên 70 dòng để huấn luyện nhanh", 30) in prepared.rules


def test_quy_uoc_csv_duoc_giu_khi_huan_luyen_va_du_doan():
    rows = [f"{2_000 + (i * 19) % 73:,}|{1_000 + i:,}".replace(",", ".") for i in range(70)]
    raw = A.read_csv_bytes(("price|area\n" + "\n".join(rows)).encode(), sep="|", decimal=",")
    assert A.suggest_target(raw)[0] == "price"
    prepared = A.prepare(raw, "price")
    assert prepared.y.iloc[0] == 2000
    assert prepared.X["area"].iloc[1] == 1001
    assert prepared.spec["decimals"]["area"] == ","
    new = pd.DataFrame({"area": ["1.234", "1.234,5"]})
    assert A._derive(new, prepared.spec)["area"].tolist() == [1234, 1234.5]


def test_tu_choi_csv_va_dataframe_vuot_so_o(monkeypatch):
    monkeypatch.setattr(A, "MAX_CELLS", 4)
    assert A.read_csv_bytes(b"a,b\n1,2\n3,4").size == 4
    with pytest.raises(ValueError, match="giới hạn 4 ô"):
        A.read_csv_bytes(b"a,b\n1,2\n3,4\n5,6")
    with pytest.raises(ValueError, match="giới hạn 4 ô"):
        A.prepare(pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}), "b")


def test_model_quota(model, tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MODEL_DIR", tmp_path)
    monkeypatch.setattr(A, "MODEL_LIMIT", 1)
    A.save(model, "one", owner_id=1)
    with pytest.raises(FileExistsError):
        A.save(model, "one", owner_id=1)
    A.save(model, "one", owner_id=1, overwrite=True)
    with pytest.raises(ValueError):
        A.save(model, "two", owner_id=1)
    monkeypatch.setattr(A, "MODEL_BYTES", 1)
    with pytest.raises(ValueError):
        A.save(model, "one", owner_id=1, overwrite=True)
    assert A.load("one", owner_id=1).meta == model.meta
    A.delete_saved("one", owner_id=1)
    assert A.list_saved(owner_id=1) == []


def test_training_queue_status_cancel_and_capacity(monkeypatch):
    import training_job
    release = Event()
    started = [Event(), Event()]

    def work(args):
        started[args[1]].set()
        assert release.wait(10)
        return args[1]

    monkeypatch.setattr(training_job, "MAX_QUEUED", 1)
    monkeypatch.setattr(training_job, "_run", work)
    jobs = [training_job.submit(None, i, None, []) for i in range(2)]
    try:
        assert all(event.wait(5) for event in started)
        assert all(training_job.job_status(job)["state"] == "running" for job in jobs)
        assert not training_job.cancel(jobs[0])
        waiting = training_job.submit(None, 2, None, [], owner_id=5)
        assert training_job.job_status(waiting.job_id) == {
            "job_id": waiting.job_id, "state": "queued", "position": 1,
        }
        with pytest.raises(ValueError, match="Hàng đợi huấn luyện đã đầy"):
            training_job.submit(None, 3, None, [])
        assert training_job.cancel(waiting.job_id)
        assert training_job.job_status(waiting)["state"] == "cancelled"
    finally:
        release.set()
    assert [job.result(timeout=5) for job in jobs] == [0, 1]


def test_training_timeout_and_retry(monkeypatch):
    import training_job
    assert training_job.TIME_LIMIT == 300
    monkeypatch.setattr(training_job, "TIME_LIMIT", 0.01)
    df = make_df(100)
    job = training_job.submit(df, "price", None, [])
    with pytest.raises(ValueError, match="vượt giới hạn"):
        job.result(timeout=30)
    assert training_job.job_status(job)["state"] == "error"
    monkeypatch.setattr(training_job, "TIME_LIMIT", 60)
    assert training_job.submit(make_df(100), "price", None, []).result(timeout=90).meta["target"] == "price"
