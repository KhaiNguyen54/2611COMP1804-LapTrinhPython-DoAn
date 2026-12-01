"""Kiểm tra và chuẩn hóa dữ liệu nhà trước khi ghi vào CSDL hoặc đưa vào mô hình (không phụ thuộc CSDL)."""
import datetime as dt
import math
from collections.abc import Mapping

PROPERTY_TYPES = {"h": "h — nhà riêng", "t": "t — nhà liền kề", "u": "u — căn hộ/unit"}
OPTIONAL_INT = ("bathroom", "car", "year_built")
OPTIONAL_FLOAT = ("landsize", "building_area")
HOUSE_LIMITS = {
    "rooms": (1, 20), "bathroom": (1, 10), "car": (0, 20), "year_built": (1800, 2030),
    # Diện tích dùng cận dưới mở, các trường số nguyên dùng cận đóng.
    "landsize": (0, 100_000), "building_area": (0, 10_000), "price": (1, 100_000_000),
}
SALE_DATE_MIN = dt.date(1800, 1, 1)
SALE_DATE_MAX = dt.date(2030, 12, 31)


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
        out[k] = v
        if v is None or isinstance(v, int):
            continue
        try:
            number = float(v)
            if number.is_integer():
                out[k] = int(number)
        except (TypeError, ValueError, OverflowError):
            pass
    for k in OPTIONAL_FLOAT:
        v = _none(out.get(k))
        try:
            out[k] = v if v is None or isinstance(v, bool) else float(v)
        except (TypeError, ValueError, OverflowError):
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
    if not isinstance(d, Mapping):
        return ["Thông tin nhà phải là bản ghi có các trường dữ liệu."]
    return _house_errors(normalize_house(d))


def checked_house(d: dict) -> dict:
    if not isinstance(d, Mapping):
        raise ValueError("Thông tin nhà phải là bản ghi có các trường dữ liệu.")
    d = normalize_house(d)
    errors = _house_errors(d)
    if errors:
        raise ValueError(" ".join(errors))
    return d


def house_warnings(d: dict) -> list[str]:
    """Cảnh báo các tổ hợp bất thường vẫn có thể xuất hiện ở nhà nhiều tầng."""
    if not isinstance(d, Mapping):
        return []
    values = normalize_house(d)
    rooms, bath = values.get("rooms"), values.get("bathroom")
    land, area = values.get("landsize"), values.get("building_area")
    notes = []
    if type(rooms) is int and type(bath) is int and 0 < rooms < bath:
        notes.append("Số phòng tắm lớn hơn số phòng. Hãy đối chiếu lại hai số.")
    if (values.get("property_type") == "h" and type(land) in (int, float) and type(area) in (int, float)
            and 0 < land < area <= HOUSE_LIMITS["building_area"][1]):
        notes.append("Diện tích xây dựng lớn hơn diện tích đất. Hãy kiểm tra cách tính diện tích các tầng.")
    return notes


def _house_errors(d: dict) -> list:
    errs = []
    suburb = d.get("suburb")
    if suburb is None:
        errs.append("Chưa chọn suburb.")
    elif not isinstance(suburb, str):
        errs.append("Tên suburb phải là chuỗi.")
    elif len(suburb) > 60:
        errs.append("Tên suburb quá dài (tối đa 60 ký tự).")
    property_type = d.get("property_type")
    if not isinstance(property_type, str) or property_type not in PROPERTY_TYPES:
        errs.append("Loại nhà phải là h, t hoặc u.")

    def in_range(name, label, lo, hi, optional=False):
        v = d.get(name)
        if v is None:
            if not optional:
                errs.append(f"Thiếu {label}.")
            return
        if not isinstance(v, int) or isinstance(v, bool):
            errs.append(f"{label} phải là số nguyên hữu hạn.")
        elif not (lo <= v <= hi):
            errs.append(f"{label} phải trong khoảng {lo}–{hi}.")

    in_range("rooms", "số phòng", *HOUSE_LIMITS["rooms"])
    in_range("bathroom", "số phòng tắm", *HOUSE_LIMITS["bathroom"], optional=True)
    in_range("car", "số chỗ đậu xe", *HOUSE_LIMITS["car"], optional=True)
    in_range("year_built", "năm xây", *HOUSE_LIMITS["year_built"], optional=True)
    in_range("price", "giá", *HOUSE_LIMITS["price"])
    for name, label in (("landsize", "diện tích đất"), ("building_area", "diện tích xây dựng")):
        lo, hi = HOUSE_LIMITS[name]
        v = d.get(name)
        if v is not None:
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                errs.append(f"{label} phải là số.")
            elif not (lo < v <= hi):
                errs.append(f"{label} phải lớn hơn {lo} và không quá {hi:,} m².")
    sale_date = d.get("sale_date")
    year_built = d.get("year_built")
    if not isinstance(sale_date, dt.date):
        errs.append("Ngày bán không hợp lệ (định dạng YYYY-MM-DD).")
    elif not SALE_DATE_MIN <= sale_date <= SALE_DATE_MAX:
        errs.append(f"Ngày bán phải nằm trong giai đoạn {SALE_DATE_MIN.year}–{SALE_DATE_MAX.year}.")
    elif isinstance(year_built, int) and not isinstance(year_built, bool) and year_built > sale_date.year:
        errs.append("Năm xây phải trước hoặc bằng năm bán.")
    for name, n in (("address", 120), ("note", 255)):
        value = d.get(name)
        if value is not None and not isinstance(value, str):
            errs.append(f"{name} phải là chuỗi.")
        elif value is not None and len(value) > n:
            errs.append(f"{name} quá dài (tối đa {n} ký tự).")
    return errs
