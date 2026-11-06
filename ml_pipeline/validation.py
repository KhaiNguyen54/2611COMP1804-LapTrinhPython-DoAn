"""Kiểm tra và chuẩn hóa dữ liệu nhà trước khi ghi vào CSDL hoặc đưa vào mô hình (không phụ thuộc CSDL)."""
import datetime as dt
import math

PROPERTY_TYPES = {"h": "h — nhà riêng", "t": "t — nhà liền kề", "u": "u — căn hộ/unit"}
OPTIONAL_INT = ("bathroom", "car", "year_built")
OPTIONAL_FLOAT = ("landsize", "building_area")


def _none(v):
    """NaN/chuỗi rỗng/None -> None."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, str) and not v.strip():
        return None
    return v


def normalize_house(d: dict) -> dict:
    """Trả về bản sao đã đưa kiểu về int/float/date/None; giá trị sai kiểu giữ nguyên để validate báo lỗi."""
    out = dict(d)
    for k in ("suburb", "address", "note", "property_type"):
        v = _none(out.get(k))
        out[k] = v.strip() if isinstance(v, str) else v
    for k in ("rooms", "price") + OPTIONAL_INT:
        v = _none(out.get(k))
        try:
            out[k] = None if v is None else int(round(float(v)))
        except (TypeError, ValueError):
            out[k] = v
    for k in OPTIONAL_FLOAT:
        v = _none(out.get(k))
        try:
            out[k] = None if v is None else float(v)
        except (TypeError, ValueError):
            out[k] = v
    v = _none(out.get("sale_date"))
    if isinstance(v, dt.datetime):
        v = v.date()
    elif isinstance(v, str):
        try:
            v = dt.date.fromisoformat(v)
        except ValueError:
            pass
    out["sale_date"] = v
    return out


def validate_house(d: dict) -> list:
    """Trả về danh sách lỗi (rỗng nếu hợp lệ). Ngưỡng khớp với ràng buộc CHECK trong sql/schema.sql."""
    d = normalize_house(d)
    errs = []
    if not d.get("suburb"):
        errs.append("Chưa chọn suburb.")
    elif len(d["suburb"]) > 60:
        errs.append("Tên suburb quá dài (tối đa 60 ký tự).")
    if d.get("property_type") not in PROPERTY_TYPES:
        errs.append("Loại nhà phải là h, t hoặc u.")

    def in_range(name, label, lo, hi, optional=False):
        v = d.get(name)
        if v is None:
            if not optional:
                errs.append(f"Thiếu {label}.")
            return
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            errs.append(f"{label} phải là số.")
        elif not (lo <= v <= hi):
            errs.append(f"{label} phải trong khoảng {lo}–{hi}.")

    in_range("rooms", "số phòng", 1, 20)
    in_range("bathroom", "số phòng tắm", 1, 10, optional=True)
    in_range("car", "số chỗ đậu xe", 0, 20, optional=True)
    in_range("year_built", "năm xây", 1800, 2030, optional=True)
    in_range("price", "giá", 1, 100_000_000)
    for name, label, hi in (("landsize", "diện tích đất", 100_000), ("building_area", "diện tích xây dựng", 10_000)):
        v = d.get(name)
        if v is not None:
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                errs.append(f"{label} phải là số.")
            elif not (0 < v <= hi):
                errs.append(f"{label} phải lớn hơn 0 và không quá {hi:,} m².")
    if not isinstance(d.get("sale_date"), dt.date):
        errs.append("Ngày bán không hợp lệ (định dạng YYYY-MM-DD).")
    for name, n in (("address", 120), ("note", 255)):
        if d.get(name) and len(d[name]) > n:
            errs.append(f"{name} quá dài (tối đa {n} ký tự).")
    return errs
