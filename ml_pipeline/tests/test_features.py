import pathlib

import numpy as np
import pandas as pd

import features as F

ROOT = pathlib.Path(__file__).resolve().parents[1]
TRAIN = pd.read_csv(ROOT / "data" / "train.csv", parse_dates=["Date"])
VAL = pd.read_csv(ROOT / "data" / "val.csv", parse_dates=["Date"])
TEST = pd.read_csv(ROOT / "data" / "test.csv", parse_dates=["Date"])


def _raw(**over):
    d = {"Date": "01/06/2017", "YearBuilt": 1950, "Landsize": 200, "BuildingArea": 120, "Bathroom": 1, "CouncilArea": "Yarra"}
    d.update(over)
    return pd.DataFrame([d])


def test_clean_dat_gia_tri_vo_ly_thanh_thieu():
    out = F.clean(_raw(YearBuilt=1196, Landsize=0, BuildingArea=0, Bathroom=0, CouncilArea=np.nan))
    r = out.iloc[0]
    assert pd.isna(r.YearBuilt) and pd.isna(r.Landsize) and pd.isna(r.BuildingArea) and pd.isna(r.Bathroom)
    assert r.CouncilArea == "Unknown"


def test_clean_ngoai_lai_lon_thanh_thieu_va_giu_gia_tri_dung():
    out = F.clean(pd.concat([_raw(Landsize=433014, BuildingArea=44515), _raw()], ignore_index=True))
    assert pd.isna(out.loc[0, "Landsize"]) and pd.isna(out.loc[0, "BuildingArea"])
    assert out.loc[1, "Landsize"] == 200 and out.loc[1, "BuildingArea"] == 120


def test_clean_khong_xoa_dong():
    raw = pd.read_csv(ROOT.parent / "data" / "melb_data.csv")
    assert len(F.clean(raw)) == len(raw) == 13580


def test_engineer_tuoi_nha_khong_am():
    d = F.engineer(F.clean(_raw(YearBuilt=2020)))  # xây sau ngày bán
    assert pd.isna(d.loc[0, "HouseAge"])
    d = F.engineer(F.clean(_raw()))
    assert d.loc[0, "HouseAge"] == 67 and d.loc[0, "SaleMonth"] == 6


def test_chia_theo_thoi_gian_khong_chong_lan():
    assert TRAIN.Date.max() < VAL.Date.min() and VAL.Date.max() < TEST.Date.min()
    assert len(TRAIN) + len(VAL) + len(TEST) == 13580


def test_preprocessor_khong_con_nan_va_chiu_duoc_gia_tri_la():
    pre = F.build_preprocessor().fit(TRAIN[F.FEATURES], TRAIN["y"])
    X = pre.transform(VAL[F.FEATURES])
    assert not np.isnan(X).any()
    odd = VAL[F.FEATURES].head(3).copy()
    odd["Suburb"] = "Suburb chưa từng thấy"
    odd["Type"] = "z"
    odd["Landsize"] = np.nan
    assert not np.isnan(pre.transform(odd)).any()


def test_preprocessor_chi_hoc_tu_train():
    """Chống rò rỉ: median dùng để điền phải đúng là median của tập train, không phải của val."""
    pre = F.build_preprocessor().fit(TRAIN[F.FEATURES], TRAIN["y"])
    imp = pre.named_transformers_["num"]["imp"]
    i = F.NUM_COLS.index("Rooms")
    assert imp.statistics_[i] == TRAIN["Rooms"].median()
