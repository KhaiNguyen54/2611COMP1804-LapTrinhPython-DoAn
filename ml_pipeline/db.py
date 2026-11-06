"""Lớp truy cập MySQL: kết nối, khởi tạo lược đồ, thêm/xem/sửa/xóa, tìm kiếm và lọc.

Quy ước:
- Cấu hình đọc từ biến môi trường (hoặc tệp .env cạnh file này), không ghi mật khẩu trong mã.
- Mọi giá trị từ người dùng đều đi qua tham số (%s); tên cột sắp xếp lấy từ danh sách cố định.
"""
import os
import re
import pathlib
from contextlib import contextmanager

import pymysql
from pymysql.constants import CLIENT

from validation import normalize_house, validate_house

BASE = pathlib.Path(__file__).parent
SCHEMA_FILE = BASE / "sql" / "schema.sql"
DBError = pymysql.MySQLError

ORDERS = {
    "Mới nhập nhất": "h.house_id DESC",
    "Giá tăng dần": "h.price ASC, h.house_id ASC",
    "Giá giảm dần": "h.price DESC, h.house_id ASC",
    "Ngày bán mới nhất": "h.sale_date DESC, h.house_id DESC",
    "Suburb A–Z": "h.suburb ASC, h.house_id DESC",
}


# ---------------------------------------------------------------- cấu hình & kết nối
def _load_dotenv():
    f = BASE / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def get_config() -> dict:
    _load_dotenv()
    return {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "root"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "database": os.environ.get("MYSQL_DATABASE", "nha_dat"),
    }


def _safe_db_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", name):
        raise ValueError("Tên CSDL chỉ gồm chữ, số và dấu gạch dưới (tối đa 64 ký tự).")
    return name


@contextmanager
def connect(use_database: bool = True, timeout: int = 3):
    cfg = get_config()
    conn = pymysql.connect(
        host=cfg["host"], port=cfg["port"], user=cfg["user"], password=cfg["password"],
        database=cfg["database"] if use_database else None, charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor, connect_timeout=timeout,
        client_flag=CLIENT.FOUND_ROWS,  # rowcount = số dòng khớp, kể cả khi giá trị không đổi
    )
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def check() -> tuple:
    """(True, '') nếu dùng được; ngược lại (False, lý do ngắn gọn)."""
    try:
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema = DATABASE() "
                        "AND table_name IN ('suburbs','houses','predictions')")
            if cur.fetchone()["n"] < 3:
                return False, "Đã kết nối MySQL nhưng chưa có bảng. Chạy: python init_db.py"
        return True, ""
    except pymysql.MySQLError as e:
        return False, f"Không kết nối được MySQL ({e.args[1] if len(e.args) > 1 else e})."
    except Exception as e:  # noqa: BLE001
        return False, f"Không kết nối được MySQL ({e})."


# ---------------------------------------------------------------- khởi tạo
def create_database_if_missing():
    name = _safe_db_name(get_config()["database"])
    with connect(use_database=False) as c, c.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")


def init_schema():
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    with connect() as c, c.cursor() as cur:
        for stmt in (s.strip() for s in sql.split(";\n")):
            if stmt.strip(";").strip():
                cur.execute(stmt)


def reset_data():
    """Xóa toàn bộ dữ liệu (giữ cấu trúc bảng)."""
    with connect() as c, c.cursor() as cur:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for t in ("predictions", "houses", "suburbs"):
            cur.execute(f"TRUNCATE TABLE {t}")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")


def bulk_insert_suburbs(rows: list):
    sql = ("INSERT INTO suburbs (suburb, council_area, region_name, distance, latitude, longitude, property_count) "
           "VALUES (%(suburb)s, %(council_area)s, %(region_name)s, %(distance)s, %(latitude)s, %(longitude)s, %(property_count)s) "
           "ON DUPLICATE KEY UPDATE council_area=VALUES(council_area), region_name=VALUES(region_name), distance=VALUES(distance), "
           "latitude=VALUES(latitude), longitude=VALUES(longitude), property_count=VALUES(property_count)")
    with connect() as c, c.cursor() as cur:
        cur.executemany(sql, rows)


def bulk_insert_houses(rows: list, batch: int = 2000):
    sql = ("INSERT INTO houses (suburb, property_type, rooms, bathroom, car, landsize, building_area, year_built, sale_date, price, address) "
           "VALUES (%(suburb)s, %(property_type)s, %(rooms)s, %(bathroom)s, %(car)s, %(landsize)s, %(building_area)s, "
           "%(year_built)s, %(sale_date)s, %(price)s, %(address)s)")
    with connect() as c, c.cursor() as cur:
        for i in range(0, len(rows), batch):
            cur.executemany(sql, rows[i:i + batch])


# ---------------------------------------------------------------- suburbs
def list_suburbs() -> list:
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT * FROM suburbs ORDER BY suburb")
        return cur.fetchall()


# ---------------------------------------------------------------- houses
def _validated(data: dict) -> dict:
    d = normalize_house(data)
    errs = validate_house(d)
    if errs:
        raise ValueError(" ".join(errs))
    return d


_HOUSE_COLS = ("suburb", "property_type", "rooms", "bathroom", "car", "landsize", "building_area",
               "year_built", "sale_date", "price", "address", "note")


def add_house(data: dict) -> int:
    d = _validated(data)
    with connect() as c, c.cursor() as cur:
        cur.execute(f"INSERT INTO houses ({', '.join(_HOUSE_COLS)}) VALUES ({', '.join(['%s'] * len(_HOUSE_COLS))})",
                    [d.get(k) for k in _HOUSE_COLS])
        return cur.lastrowid


def get_house(house_id: int):
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT * FROM houses WHERE house_id = %s", (house_id,))
        return cur.fetchone()


def update_house(house_id: int, data: dict) -> bool:
    d = _validated(data)
    with connect() as c, c.cursor() as cur:
        cur.execute(f"UPDATE houses SET {', '.join(k + ' = %s' for k in _HOUSE_COLS)} WHERE house_id = %s",
                    [d.get(k) for k in _HOUSE_COLS] + [house_id])
        return cur.rowcount > 0


def delete_house(house_id: int) -> bool:
    with connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM houses WHERE house_id = %s", (house_id,))
        return cur.rowcount > 0


def _like(s: str) -> str:
    return "%" + s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _where(f: dict) -> tuple:
    cond, args = [], []
    if f.get("suburbs"):
        cond.append(f"h.suburb IN ({', '.join(['%s'] * len(f['suburbs']))})"); args += list(f["suburbs"])
    if f.get("types"):
        cond.append(f"h.property_type IN ({', '.join(['%s'] * len(f['types']))})"); args += list(f["types"])
    for key, sql in (("price_min", "h.price >= %s"), ("price_max", "h.price <= %s"), ("rooms_min", "h.rooms >= %s"),
                     ("rooms_max", "h.rooms <= %s"), ("date_from", "h.sale_date >= %s"), ("date_to", "h.sale_date <= %s")):
        if f.get(key) is not None:
            cond.append(sql); args.append(f[key])
    kw = (f.get("keyword") or "").strip()
    if kw:
        cond.append("(h.address LIKE %s OR h.note LIKE %s OR h.suburb LIKE %s)"); args += [_like(kw)] * 3
    return (" WHERE " + " AND ".join(cond)) if cond else "", args


def search_houses(filters: dict = None, order: str = "Mới nhập nhất", page: int = 1, page_size: int = 20) -> tuple:
    """Trả về (danh sách dòng của trang, tổng số dòng khớp)."""
    filters = filters or {}
    order_sql = ORDERS.get(order, ORDERS["Mới nhập nhất"])
    page, page_size = max(int(page), 1), min(max(int(page_size), 1), 500)
    where, args = _where(filters)
    with connect() as c, c.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS n FROM houses h{where}", args)
        total = cur.fetchone()["n"]
        cur.execute(f"SELECT h.* FROM houses h{where} ORDER BY {order_sql} LIMIT %s OFFSET %s",
                    args + [page_size, (page - 1) * page_size])
        return cur.fetchall(), total


def house_stats() -> dict:
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n, MIN(price) AS pmin, MAX(price) AS pmax, MIN(sale_date) AS dmin, "
                    "MAX(sale_date) AS dmax FROM houses")
        return cur.fetchone()


# ---------------------------------------------------------------- predictions
_PRED_COLS = ("house_id", "suburb", "property_type", "rooms", "bathroom", "car", "distance", "landsize",
              "building_area", "year_built", "sale_month", "sale_year", "predicted_price", "price_low",
              "price_high", "actual_price", "model_version")


def add_prediction(data: dict) -> int:
    d = dict(data)
    for k in ("predicted_price", "price_low", "price_high", "actual_price"):
        if d.get(k) is not None:
            d[k] = int(round(float(d[k])))
    with connect() as c, c.cursor() as cur:
        cur.execute(f"INSERT INTO predictions ({', '.join(_PRED_COLS)}) VALUES ({', '.join(['%s'] * len(_PRED_COLS))})",
                    [d.get(k) for k in _PRED_COLS])
        return cur.lastrowid


def list_predictions(suburb: str = None, page: int = 1, page_size: int = 20) -> tuple:
    page, page_size = max(int(page), 1), min(max(int(page_size), 1), 500)
    where, args = ("WHERE suburb = %s", [suburb]) if suburb else ("", [])
    with connect() as c, c.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS n FROM predictions {where}", args)
        total = cur.fetchone()["n"]
        cur.execute(f"SELECT * FROM predictions {where} ORDER BY prediction_id DESC LIMIT %s OFFSET %s",
                    args + [page_size, (page - 1) * page_size])
        return cur.fetchall(), total


def set_actual_price(prediction_id: int, actual_price) -> bool:
    if actual_price is not None and int(actual_price) <= 0:
        raise ValueError("Giá thực tế phải lớn hơn 0.")
    with connect() as c, c.cursor() as cur:
        cur.execute("UPDATE predictions SET actual_price = %s WHERE prediction_id = %s",
                    (None if actual_price is None else int(actual_price), prediction_id))
        return cur.rowcount > 0


def delete_prediction(prediction_id: int) -> bool:
    with connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM predictions WHERE prediction_id = %s", (prediction_id,))
        return cur.rowcount > 0
