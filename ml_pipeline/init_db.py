"""Tạo CSDL MySQL, áp dụng lược đồ và nạp dữ liệu nhà từ data/melb_data.csv (đã làm sạch).

Chạy:  python init_db.py            # tạo CSDL + bảng, nạp dữ liệu nếu bảng houses còn trống
       python init_db.py --reset    # xóa dữ liệu cũ rồi nạp lại
       python init_db.py --no-seed  # chỉ tạo bảng
Cấu hình kết nối qua biến môi trường MYSQL_HOST/PORT/USER/PASSWORD/DATABASE (xem .env.example).
Nếu đặt ADMIN_USERNAME và ADMIN_PASSWORD thì tạo quản trị viên đầu tiên (không đổi gì nếu tài khoản đã có).
`--reset` chỉ xóa dữ liệu nhà và lịch sử dự đoán, KHÔNG xóa tài khoản."""
import argparse
import os
import pathlib

import numpy as np
import pandas as pd

import auth
import db
import features as F

DATA = pathlib.Path(__file__).parent.parent / "data" / "melb_data.csv"


def _py(v):
    """numpy/NaN -> kiểu Python thuần hoặc None, để PyMySQL ghi được."""
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
        return None
    return v.item() if hasattr(v, "item") else v


def mode(s: pd.Series):
    return s.mode().iloc[0]


def build_rows(raw: pd.DataFrame) -> tuple:
    """Từ dữ liệu thô -> (danh sách suburb, danh sách nhà) đã làm sạch theo features.clean."""
    df = F.clean(raw)
    sub = df.groupby("Suburb").agg(council_area=("CouncilArea", mode), region_name=("Regionname", mode),
                                   distance=("Distance", "median"), latitude=("Lattitude", "median"),
                                   longitude=("Longtitude", "median"), property_count=("Propertycount", "median")).reset_index()
    sub["property_count"] = sub["property_count"].round().astype(int)
    suburbs = [{k: _py(v) for k, v in r.items()} for r in sub.rename(columns={"Suburb": "suburb"}).to_dict("records")]
    houses = []
    for r in df.itertuples(index=False):
        houses.append({
            "suburb": r.Suburb, "property_type": r.Type, "rooms": int(r.Rooms),
            "bathroom": None if pd.isna(r.Bathroom) else int(r.Bathroom),
            "car": None if pd.isna(r.Car) else int(r.Car),
            "landsize": _py(r.Landsize), "building_area": _py(r.BuildingArea),
            "year_built": None if pd.isna(r.YearBuilt) else int(r.YearBuilt),
            "sale_date": r.Date.date(), "price": int(r.Price), "address": _py(r.Address),
        })
    return suburbs, houses


def _ensure_admin_from_env():
    user, pw = os.environ.get("ADMIN_USERNAME", "").strip(), os.environ.get("ADMIN_PASSWORD", "")
    if not user and not pw:
        return
    if not (user and pw):
        raise SystemExit("Cần đặt cả ADMIN_USERNAME và ADMIN_PASSWORD (hoặc bỏ cả hai).")
    try:
        state = auth.ensure_admin(user, pw)
    except ValueError as e:
        raise SystemExit(f"Không tạo được quản trị viên từ ADMIN_USERNAME/ADMIN_PASSWORD: {e}") from e
    print(f"Quản trị viên '{auth.normalize_username(user)}': " + ("đã tạo." if state == "created" else "đã có sẵn, giữ nguyên."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="xóa dữ liệu cũ trước khi nạp")
    ap.add_argument("--no-seed", action="store_true", help="chỉ tạo bảng, không nạp dữ liệu")
    a = ap.parse_args()
    db.create_database_if_missing()
    db.init_schema()
    print("Đã tạo CSDL và bảng.")
    _ensure_admin_from_env()
    if a.no_seed:
        return
    skip_msg = "Bảng houses đã có dữ liệu, bỏ qua nạp (dùng --reset để nạp lại)."
    if not a.reset and db.house_stats()["n"] > 0:
        print(skip_msg)
        return
    raw = pd.read_csv(DATA)
    raw["Date"] = pd.to_datetime(raw["Date"], format="%d/%m/%Y")
    suburbs, houses = build_rows(raw)
    if not db.seed_data(suburbs, houses, reset=a.reset):
        print(skip_msg)
        return
    s = db.house_stats()
    print(f"Đã nạp {len(suburbs)} suburb và {s['n']} nhà ({s['dmin']} → {s['dmax']}).")


if __name__ == "__main__":
    main()
