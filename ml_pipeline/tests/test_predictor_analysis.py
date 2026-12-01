import pathlib

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline

import analysis
import features as F
import predictor

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def model():
    """Mô hình nhỏ huấn luyện nhanh trên tập train (chỉ để kiểm tra đường đi dữ liệu, không để đo chất lượng)."""
    tr = pd.read_csv(ROOT / "data" / "train.csv", parse_dates=["Date"])
    return Pipeline([("pre", F.build_preprocessor()), ("model", HistGradientBoostingRegressor(max_iter=60, random_state=0))]).fit(tr[F.FEATURES], tr["y"])


@pytest.fixture(scope="module")
def meta():
    return predictor.load_meta()


def _row(meta, **over):
    a = dict(suburb="Richmond", ptype="h", rooms=3, bathroom=1, car=1, landsize=200, building_area=120,
             year_built=1950, sale_month=6, sale_year=2017)
    a.update(over)
    return predictor.build_row(meta, **a)


def test_dong_dau_vao_dung_cot_va_thu_tu(meta):
    r = _row(meta)
    assert list(r.columns) == F.FEATURES and len(r) == 1
    assert r.loc[0, "HouseAge"] == 67 and r.loc[0, "Regionname"] == meta["suburbs"][[s["Suburb"] for s in meta["suburbs"]].index("Richmond")]["Regionname"]


def test_gia_tri_chua_biet_thanh_nan_va_khong_lam_hong_du_doan(meta, model):
    r = _row(meta, bathroom=None, car=None, landsize=None, building_area=None, year_built=None)
    assert r[["Bathroom", "Car", "Landsize", "BuildingArea", "YearBuilt", "HouseAge"]].isna().all(axis=None)
    pred, lo, hi = predictor.predict(model, meta, r)
    assert np.isfinite([pred, lo, hi]).all()


@pytest.mark.parametrize("overrides,error", [
    ({"year_built": 2018, "sale_year": 2017}, "Năm xây phải trước hoặc bằng năm bán"),
    ({"rooms": -3}, "Số phòng"),
    ({"sale_month": 13}, "Tháng bán"),
    ({"ptype": "x"}, "loại nhà hợp lệ"),
    ({"bathroom": 0}, "Số phòng tắm"),
    ({"car": -1}, "chỗ đậu xe"),
    ({"landsize": float("inf")}, "Diện tích đất"),
    ({"building_area": 0}, "Diện tích xây dựng"),
    ({"distance": float("nan")}, "Khoảng cách"),
])
def test_tu_choi_thong_tin_du_doan_khong_hop_le(meta, overrides, error):
    with pytest.raises(ValueError, match=error):
        _row(meta, **overrides)


def test_khoang_du_doan_hop_ly(meta, model):
    pred, lo, hi = predictor.predict(model, meta, _row(meta))
    assert lo < pred < hi and 100_000 < pred < 5_000_000


def test_suburb_la_bao_loi_ro_rang(meta):
    with pytest.raises(KeyError):
        _row(meta, suburb="Nơi không có thật")


def test_moi_suburb_trong_metadata_deu_du_doan_duoc(meta, model):
    rows = pd.concat([_row(meta, suburb=s["Suburb"]) for s in meta["suburbs"]], ignore_index=True)
    assert len(rows) == len(meta["suburbs"]) and np.isfinite(model.predict(rows)).all()


# ---------------------------------------------------------------- phân tích
@pytest.fixture(scope="module")
def df():
    return analysis.load_clean()


def test_du_lieu_phan_tich_da_lam_sach(df):
    assert len(df) == 13580
    assert not (df["YearBuilt"] < 1800).any() and not (df["Landsize"] == 0).any() and not (df["BuildingArea"] == 0).any()


def test_nhan_xet_tinh_tu_du_lieu(df):
    lines = analysis.insights(df)
    assert len(lines) >= 3 and all(any(ch.isdigit() for ch in l) for l in lines)
    h = df[df.Type == "h"]["Price"].median()
    assert f"{h:,.0f}" in lines[0]  # số trong nhận xét khớp số tính lại


def test_bang_thong_ke_nhat_quan(df):
    t = analysis.stats_by(df, "Type")
    assert t["so_giao_dich"].sum() == len(df)
    assert t["gia_trung_vi"].is_monotonic_decreasing
    best, worst = analysis.top_suburbs(df)
    assert best.iloc[0]["gia_trung_vi"] > worst.iloc[0]["gia_trung_vi"] and (best["so_giao_dich"] >= 30).all()


def test_sau_bieu_do_ba_dang_khac_nhau(df):
    import matplotlib.pyplot as plt
    kinds = set()
    for _, fn in analysis.FIGURES:
        fig = fn(df)
        ax = fig.axes[0]
        assert ax.get_title() and ax.get_xlabel() is not None
        kinds.add(("hist" if ax.patches and not ax.collections else "") + ("line" if ax.lines else "") +
                  ("scatter" if ax.collections else "") + ("bar" if ax.patches else ""))
        plt.close(fig)
    assert len(analysis.FIGURES) >= 4 and len(kinds) >= 3
