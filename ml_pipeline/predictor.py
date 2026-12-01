"""Dự đoán giá: nạp mô hình, dựng dòng đầu vào đúng định dạng của pipeline, tính khoảng sai số."""
import json
import pathlib
from numbers import Integral, Real

import numpy as np
import pandas as pd
import joblib
import warnings
from sklearn.exceptions import InconsistentVersionWarning

import features as F
from validation import HOUSE_LIMITS, PROPERTY_TYPES

BASE = pathlib.Path(__file__).parent
PRED_ROOMS = (1, 10)
PRED_BUILD_YEAR = (1800, 2018)
PRED_SALE_YEAR = (2016, 2030)
PRED_BATHROOM = (1, 8)
PRED_CAR = (0, 10)
PRED_DISTANCE = (0.0, 60.0)


def load_meta() -> dict:
    return json.loads((BASE / "models" / "app_metadata.json").read_text(encoding="utf-8"))


def load_model():
    path = BASE / "models" / "best_pipeline.joblib"
    try:
        artifact = path.open("rb")
    except FileNotFoundError:
        from train_model import train_and_save
        return train_and_save()
    with artifact, warnings.catch_warnings():
        warnings.simplefilter("error", InconsistentVersionWarning)
        return joblib.load(artifact)


def suburb_table(meta: dict) -> pd.DataFrame:
    return pd.DataFrame(meta["suburbs"]).set_index("Suburb")


def nz(v):
    """None -> NaN để pipeline điền median và cờ thiếu."""
    return np.nan if v is None else v


def build_row(meta: dict, *, suburb: str, ptype: str, rooms: int, bathroom, car, landsize, building_area,
              year_built, sale_month: int, sale_year: int, distance=None) -> pd.DataFrame:
    """Một dòng đúng thứ tự cột F.FEATURES. Giá trị chưa biết truyền None (pipeline sẽ điền median + cờ thiếu)."""
    sub = suburb_table(meta)
    if suburb not in sub.index:
        raise KeyError(f"Suburb '{suburb}' không có trong dữ liệu huấn luyện.")
    if not isinstance(ptype, str) or ptype not in PROPERTY_TYPES:
        raise ValueError("Chọn loại nhà hợp lệ.")
    for value, label, (lo, hi) in (
        (rooms, "Số phòng", PRED_ROOMS),
        (sale_month, "Tháng bán", (1, 12)),
        (sale_year, "Năm bán", PRED_SALE_YEAR),
        (year_built if year_built is not None else PRED_BUILD_YEAR[0], "Năm xây", PRED_BUILD_YEAR),
        (bathroom if bathroom is not None else PRED_BATHROOM[0], "Số phòng tắm", PRED_BATHROOM),
        (car if car is not None else PRED_CAR[0], "Số chỗ đậu xe", PRED_CAR),
    ):
        if isinstance(value, bool) or not isinstance(value, Integral) or not lo <= value <= hi:
            raise ValueError(f"{label} phải là số nguyên từ {lo} đến {hi}.")
    if year_built is not None and year_built > sale_year:
        raise ValueError("Năm xây phải trước hoặc bằng năm bán.")
    for value, label, (lo, hi), inclusive in (
        (landsize, "Diện tích đất", HOUSE_LIMITS["landsize"], False),
        (building_area, "Diện tích xây dựng", HOUSE_LIMITS["building_area"], False),
        (distance, "Khoảng cách", PRED_DISTANCE, True),
    ):
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, Real) or not lo <= value <= hi:
            raise ValueError(f"{label} phải là số từ {lo} đến {hi}.")
        if value == lo and not inclusive:
            raise ValueError(f"{label} phải lớn hơn {lo}.")
    info = sub.loc[suburb]
    house_age = sale_year - year_built if year_built is not None else np.nan
    row = {
        "Landsize": nz(landsize), "BuildingArea": nz(building_area), "Rooms": rooms, "Bathroom": nz(bathroom),
        "Car": nz(car), "Distance": float(info.Distance) if distance is None else distance,
        "YearBuilt": nz(year_built), "Lattitude": info.Lattitude, "Longtitude": info.Longtitude,
        "Propertycount": info.Propertycount, "SaleMonth": sale_month, "HouseAge": house_age,
        "Type": ptype, "Regionname": info.Regionname, "Suburb": suburb, "CouncilArea": info.CouncilArea,
    }
    return pd.DataFrame([row])[F.FEATURES]


def predict(pipe, meta: dict, row: pd.DataFrame) -> tuple:
    """(giá dự đoán, cận dưới 80%, cận trên 80%) bằng AUD. Khoảng lấy từ phân vị sai số trên validation."""
    pred = float(np.exp(pipe.predict(row))[0])
    q = meta["log_ratio_q"]
    return pred, pred * float(np.exp(q["p10"])), pred * float(np.exp(q["p90"]))
