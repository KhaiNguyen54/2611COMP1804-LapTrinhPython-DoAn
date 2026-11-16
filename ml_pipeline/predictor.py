"""Dự đoán giá: nạp mô hình, dựng dòng đầu vào đúng định dạng của pipeline, tính khoảng sai số."""
import json
import pathlib

import numpy as np
import pandas as pd
import joblib
import sklearn

import features as F

BASE = pathlib.Path(__file__).parent
MODEL_VERSION = f"HistGB-sklearn{sklearn.__version__}"[:40]


def load_meta() -> dict:
    return json.loads((BASE / "models" / "app_metadata.json").read_text(encoding="utf-8"))


def load_model():
    """Nạp mô hình đã lưu; nếu file không đọc được (khác phiên bản scikit-learn) thì huấn luyện lại tại máy."""
    try:
        return joblib.load(BASE / "models" / "best_pipeline.joblib")
    except Exception:  # noqa: BLE001
        from train_model import train_and_save
        return train_and_save()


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
    info = sub.loc[suburb]
    house_age = (sale_year - year_built) if (year_built is not None and sale_year >= year_built) else np.nan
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
