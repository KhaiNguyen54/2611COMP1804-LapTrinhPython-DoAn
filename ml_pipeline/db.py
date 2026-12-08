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

from validation import checked_house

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
                        "AND table_name IN ('suburbs','houses','predictions','users')")
            if cur.fetchone()["n"] < 4 or not (_has_column(cur, "predictions", "user_id") and _has_column(cur, "houses", "created_by")):
                return False, "Đã kết nối MySQL nhưng chưa có đủ bảng hoặc cột mới. Chạy: python init_db.py"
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
    sql = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))
    with connect() as c, c.cursor() as cur:
        for stmt in (s.strip() for s in sql.split(";\n")):
            if stmt.strip(";").strip():
                cur.execute(stmt)
        _migrate(cur)


def _has_column(cur, table: str, column: str) -> bool:
    cur.execute("SELECT COUNT(*) AS n FROM information_schema.columns WHERE table_schema = DATABASE() "
                "AND table_name = %s AND column_name = %s", (table, column))
    return cur.fetchone()["n"] > 0


def _migrate(cur):
    """Nâng cấp CSDL tạo từ phiên bản cũ (CREATE TABLE IF NOT EXISTS không sửa bảng đã có). Chạy lặp lại an toàn."""
    if not _has_column(cur, "predictions", "user_id"):
        cur.execute("ALTER TABLE predictions ADD COLUMN user_id INT NULL AFTER house_id, ADD KEY idx_pred_user (user_id), "
                    "ADD CONSTRAINT fk_pred_user FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE SET NULL")
    if not _has_column(cur, "houses", "created_by"):
        cur.execute("ALTER TABLE houses ADD COLUMN created_by INT NULL AFTER note, ADD KEY idx_houses_creator (created_by), "
                    "ADD CONSTRAINT fk_houses_creator FOREIGN KEY (created_by) REFERENCES users (user_id) ON DELETE SET NULL")


def reset_data():
    """Xóa dữ liệu nhà, suburb và lịch sử dự đoán (giữ cấu trúc bảng). KHÔNG xóa tài khoản người dùng."""
    with connect() as c, c.cursor() as cur:
        _delete_seed_data(cur)


def _delete_seed_data(cur):
    for table in ("predictions", "houses", "suburbs"):
        cur.execute(f"DELETE FROM {table}")


def _insert_suburbs(cur, rows: list):
    sql = ("INSERT INTO suburbs (suburb, council_area, region_name, distance, latitude, longitude, property_count) "
           "VALUES (%(suburb)s, %(council_area)s, %(region_name)s, %(distance)s, %(latitude)s, %(longitude)s, %(property_count)s) "
           "ON DUPLICATE KEY UPDATE council_area=VALUES(council_area), region_name=VALUES(region_name), distance=VALUES(distance), "
           "latitude=VALUES(latitude), longitude=VALUES(longitude), property_count=VALUES(property_count)")
    cur.executemany(sql, rows)


def _insert_houses(cur, rows: list, batch: int):
    sql = ("INSERT INTO houses (suburb, property_type, rooms, bathroom, car, landsize, building_area, year_built, sale_date, price, address) "
           "VALUES (%(suburb)s, %(property_type)s, %(rooms)s, %(bathroom)s, %(car)s, %(landsize)s, %(building_area)s, "
           "%(year_built)s, %(sale_date)s, %(price)s, %(address)s)")
    for i in range(0, len(rows), batch):
        cur.executemany(sql, rows[i:i + batch])


def bulk_insert_suburbs(rows: list):
    with connect() as c, c.cursor() as cur:
        _insert_suburbs(cur, rows)


def bulk_insert_houses(rows: list, batch: int = 2000):
    with connect() as c, c.cursor() as cur:
        _insert_houses(cur, rows, batch)


def seed_data(suburbs: list, houses: list, *, reset: bool = False) -> bool:
    """Nạp dữ liệu trong một giao dịch. Kết nối giữ khóa đến khi commit và đóng."""
    if not houses:
        raise ValueError("Tệp không có dữ liệu nhà hợp lệ để nạp.")
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT GET_LOCK(SHA2(CONCAT('seed:', DATABASE()), 256), 10) AS acquired")
        if cur.fetchone()["acquired"] != 1:
            raise RuntimeError("Không lấy được khóa nạp dữ liệu nhà.")
        if reset:
            _delete_seed_data(cur)
        else:
            cur.execute("SELECT 1 FROM houses LIMIT 1")
            if cur.fetchone():
                return False
        _insert_suburbs(cur, suburbs)
        _insert_houses(cur, houses, batch=2000)
    return True


# ---------------------------------------------------------------- suburbs
def list_suburbs() -> list:
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT * FROM suburbs ORDER BY suburb")
        return cur.fetchall()


# ---------------------------------------------------------------- houses
_HOUSE_COLS = ("suburb", "property_type", "rooms", "bathroom", "car", "landsize", "building_area",
               "year_built", "sale_date", "price", "address", "note")


def add_house(data: dict, created_by: int | None = None) -> int:
    """Thêm nhà. `created_by` là người thêm (None cho dữ liệu gốc nạp từ tệp, chỉ quản trị sửa/xóa được)."""
    d = checked_house(data)
    cols = _HOUSE_COLS + ("created_by",)
    with connect() as c, c.cursor() as cur:
        cur.execute(f"INSERT INTO houses ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                    [d.get(k) for k in _HOUSE_COLS] + [created_by])
        return cur.lastrowid


def get_house(house_id: int):
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT * FROM houses WHERE house_id = %s", (house_id,))
        return cur.fetchone()


def _require_owner(owner_id):
    if type(owner_id) is not int or owner_id <= 0:
        raise ValueError("Cần mã tài khoản hợp lệ.")
    return owner_id


def update_house(house_id, data, *, owner_id: int):
    return _update_house(house_id, data, _require_owner(owner_id))


def admin_update_house(house_id, data):
    return _update_house(house_id, data, None)


def _update_house(house_id: int, data: dict, owner_id: int | None = None) -> bool:
    """`owner_id`: chỉ sửa được nhà do người này thêm (None = không giới hạn, dành cho quản trị). Không bao giờ đổi người thêm."""
    d = checked_house(data)
    sql, args = f"UPDATE houses SET {', '.join(k + ' = %s' for k in _HOUSE_COLS)} WHERE house_id = %s", \
        [d.get(k) for k in _HOUSE_COLS] + [house_id]
    if owner_id is not None:
        sql += " AND created_by = %s"
        args.append(int(owner_id))
    with connect() as c, c.cursor() as cur:
        cur.execute(sql, args)
        return cur.rowcount > 0


def delete_house(house_id, *, owner_id: int):
    return _delete_house(house_id, _require_owner(owner_id))


def admin_delete_house(house_id):
    return _delete_house(house_id, None)


def _delete_house(house_id: int, owner_id: int | None = None) -> bool:
    sql, args = "DELETE FROM houses WHERE house_id = %s", [house_id]
    if owner_id is not None:
        sql += " AND created_by = %s"
        args.append(int(owner_id))
    with connect() as c, c.cursor() as cur:
        cur.execute(sql, args)
        return cur.rowcount > 0


def _like(s: str) -> str:
    return "%" + s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _where(f: dict) -> tuple:
    cond, args = [], []
    if f.get("suburbs"):
        cond.append(f"h.suburb IN ({', '.join(['%s'] * len(f['suburbs']))})")
        args += list(f["suburbs"])
    if f.get("types"):
        cond.append(f"h.property_type IN ({', '.join(['%s'] * len(f['types']))})")
        args += list(f["types"])
    for key, sql in (("price_min", "h.price >= %s"), ("price_max", "h.price <= %s"), ("rooms_min", "h.rooms >= %s"),
                     ("rooms_max", "h.rooms <= %s"), ("date_from", "h.sale_date >= %s"), ("date_to", "h.sale_date <= %s")):
        if f.get(key) is not None:
            cond.append(sql)
            args.append(f[key])
    if f.get("created_by") is not None:
        cond.append("h.created_by = %s")
        args.append(int(f["created_by"]))
    kw = (f.get("keyword") or "").strip()
    if kw:
        cond.append("(h.address LIKE %s OR h.note LIKE %s OR h.suburb LIKE %s)")
        args += [_like(kw)] * 3
    return (" WHERE " + " AND ".join(cond)) if cond else "", args


def _count_rows(cur, table: str, where: str, args: list) -> int:
    cur.execute(f"SELECT COUNT(*) AS n FROM {table}{where}", args)
    return cur.fetchone()["n"]


def count_houses(filters: dict | None = None) -> int:
    with connect() as c, c.cursor() as cur:
        return _count_rows(cur, "houses h", *_where(filters or {}))


def search_houses(filters: dict | None = None, order: str = "Mới nhập nhất", page: int = 1, page_size: int = 20,
                  *, total: int | None = None) -> tuple:
    """Trả (các dòng của trang, tổng số dòng), dùng lại tổng nếu đã đếm."""
    filters = filters or {}
    order_sql = ORDERS.get(order, ORDERS["Mới nhập nhất"])
    page, page_size = max(int(page), 1), min(max(int(page_size), 1), 500)
    where, args = _where(filters)
    with connect() as c, c.cursor() as cur:
        if total is None:
            total = _count_rows(cur, "houses h", where, args)
        cur.execute(f"SELECT h.*, u.username AS creator FROM houses h LEFT JOIN users u ON u.user_id = h.created_by{where} "
                    f"ORDER BY {order_sql} LIMIT %s OFFSET %s",
                    args + [page_size, (page - 1) * page_size])
        return cur.fetchall(), total


def house_stats() -> dict:
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n, MIN(price) AS pmin, MAX(price) AS pmax, MIN(sale_date) AS dmin, "
                    "MAX(sale_date) AS dmax FROM houses")
        return cur.fetchone()


# ---------------------------------------------------------------- predictions
_PRED_COLS = ("house_id", "user_id", "suburb", "property_type", "rooms", "bathroom", "car", "distance", "landsize",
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


def _prediction_filter(suburb, user_id) -> tuple:
    cond, args = [], []
    if suburb:
        cond.append("p.suburb = %s")
        args.append(suburb)
    if user_id is not None:
        cond.append("p.user_id = %s")
        args.append(int(user_id))
    return (" WHERE " + " AND ".join(cond)) if cond else "", args


def count_predictions(suburb=None, *, user_id: int):
    return _count_predictions(suburb, _require_owner(user_id))


def admin_count_predictions(suburb=None):
    return _count_predictions(suburb, None)


def _count_predictions(suburb: str | None = None, user_id: int | None = None) -> int:
    with connect() as c, c.cursor() as cur:
        return _count_rows(cur, "predictions p", *_prediction_filter(suburb, user_id))


def list_predictions(suburb=None, page=1, page_size=20, *, user_id: int, total=None):
    return _list_predictions(suburb, page, page_size, _require_owner(user_id), total=total)


def admin_list_predictions(suburb=None, page=1, page_size=20, *, total=None):
    return _list_predictions(suburb, page, page_size, None, total=total)


def _list_predictions(suburb: str | None = None, page: int = 1, page_size: int = 20, user_id: int | None = None,
                     *, total: int | None = None) -> tuple:
    """Lịch sử mới nhất trước, giới hạn theo `user_id` nếu có."""
    page, page_size = max(int(page), 1), min(max(int(page_size), 1), 500)
    where, args = _prediction_filter(suburb, user_id)
    with connect() as c, c.cursor() as cur:
        if total is None:
            total = _count_rows(cur, "predictions p", where, args)
        cur.execute(f"SELECT p.*, u.username FROM predictions p LEFT JOIN users u ON u.user_id = p.user_id{where} "
                    "ORDER BY p.prediction_id DESC LIMIT %s OFFSET %s", args + [page_size, (page - 1) * page_size])
        return cur.fetchall(), total


def set_actual_price(prediction_id, actual_price, *, owner_id: int):
    return _set_actual_price(prediction_id, actual_price, _require_owner(owner_id))


def admin_set_actual_price(prediction_id, actual_price):
    return _set_actual_price(prediction_id, actual_price, None)


def _set_actual_price(prediction_id: int, actual_price, owner_id: int | None = None) -> bool:
    """`owner_id`: chỉ sửa được lượt của người này (None = không giới hạn, dành cho quản trị)."""
    if actual_price is not None and int(actual_price) <= 0:
        raise ValueError("Giá thực tế phải lớn hơn 0.")
    sql, args = "UPDATE predictions SET actual_price = %s WHERE prediction_id = %s", [
        None if actual_price is None else int(actual_price), prediction_id]
    if owner_id is not None:
        sql += " AND user_id = %s"
        args.append(int(owner_id))
    with connect() as c, c.cursor() as cur:
        cur.execute(sql, args)
        return cur.rowcount > 0


def delete_prediction(prediction_id, *, owner_id: int):
    return _delete_prediction(prediction_id, _require_owner(owner_id))


def admin_delete_prediction(prediction_id):
    return _delete_prediction(prediction_id, None)


def _delete_prediction(prediction_id: int, owner_id: int | None = None) -> bool:
    sql, args = "DELETE FROM predictions WHERE prediction_id = %s", [prediction_id]
    if owner_id is not None:
        sql += " AND user_id = %s"
        args.append(int(owner_id))
    with connect() as c, c.cursor() as cur:
        cur.execute(sql, args)
        return cur.rowcount > 0


# ---------------------------------------------------------------- users
ROLES = ("admin", "user")
_USER_PUBLIC = "user_id, username, role, failed_logins, last_login, created_at"


def create_user(username: str, password_hash: str, role: str = "user") -> int:
    """Tạo tài khoản. `username` phải được chuẩn hóa/kiểm tra ở auth.py. Trùng tên -> ValueError."""
    if role not in ROLES:
        raise ValueError("Vai trò không hợp lệ.")
    try:
        with connect() as c, c.cursor() as cur:
            cur.execute("INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                        (username, password_hash, role))
            return cur.lastrowid
    except pymysql.IntegrityError as e:
        if e.args and e.args[0] == 1062:
            raise ValueError("Tên đăng nhập đã được dùng.") from None
        raise


def get_user_by_name(username: str):
    """Dòng đầy đủ (kèm password_hash và cờ `locked` tính theo đồng hồ của MySQL) hoặc None."""
    with connect() as c, c.cursor() as cur:
        cur.execute("SELECT *, (locked_until IS NOT NULL AND locked_until > NOW()) AS locked "
                    "FROM users WHERE username = %s", (username,))
        return cur.fetchone()


def get_user(user_id: int):
    """Thông tin tài khoản và dấu vết xác thực phiên, không trả bản băm mật khẩu."""
    with connect() as c, c.cursor() as cur:
        cur.execute(f"SELECT {_USER_PUBLIC}, LOWER(SHA2(password_hash, 256)) AS session_token "
                    "FROM users WHERE user_id = %s", (user_id,))
        return cur.fetchone()


def list_users() -> list:
    with connect() as c, c.cursor() as cur:
        cur.execute(f"SELECT {_USER_PUBLIC}, (locked_until IS NOT NULL AND locked_until > NOW()) AS locked "
                    "FROM users ORDER BY user_id")
        return cur.fetchall()


def record_login_failure(user_id: int, max_attempts: int, max_wait_seconds: int):
    """Từ lần sai thứ max_attempts, tăng thời gian chờ thêm 2 giây mỗi lần đến mức trần."""
    with connect() as c, c.cursor() as cur:
        cur.execute("UPDATE users SET "
                    "locked_until = IF(failed_logins + 1 >= %s, "
                    "TIMESTAMPADD(SECOND, LEAST(%s, 2 * (failed_logins + 2 - %s)), NOW()), NULL), "
                    "failed_logins = LEAST(failed_logins + 1, %s) "
                    "WHERE user_id = %s AND (locked_until IS NULL OR locked_until <= NOW())",
                    (max_attempts, max_wait_seconds, max_attempts, max_attempts + max_wait_seconds, user_id))


def record_login_success(user_id: int):
    with connect() as c, c.cursor() as cur:
        cur.execute("UPDATE users SET failed_logins = 0, locked_until = NULL, last_login = NOW() WHERE user_id = %s",
                    (user_id,))


def set_password_hash(user_id: int, password_hash: str, *, expected_hash: str | None = None) -> bool:
    """Đặt mật khẩu mới và mở khóa tài khoản."""
    sql = "UPDATE users SET password_hash = %s, failed_logins = 0, locked_until = NULL WHERE user_id = %s"
    args: tuple = (password_hash, user_id)
    if expected_hash is not None:
        sql += " AND password_hash = %s"
        args += (expected_hash,)
    with connect() as c, c.cursor() as cur:
        cur.execute(sql, args)
        return cur.rowcount > 0


def _lock_admins(cur) -> list:
    cur.execute("SELECT user_id FROM users WHERE role = 'admin' FOR UPDATE")
    return [r["user_id"] for r in cur.fetchall()]


def set_role(user_id: int, role: str) -> bool:
    """Đổi vai trò. Không cho hạ quyền quản trị viên cuối cùng."""
    if role not in ROLES:
        raise ValueError("Vai trò không hợp lệ.")
    with connect() as c, c.cursor() as cur:
        if role != "admin" and _lock_admins(cur) == [user_id]:
            raise ValueError("Không thể hạ quyền quản trị viên cuối cùng.")
        cur.execute("UPDATE users SET role = %s WHERE user_id = %s AND role <> %s", (role, user_id, role))
        return cur.rowcount > 0


def delete_user(user_id: int) -> bool:
    """Xóa tài khoản (lịch sử dự đoán của họ được giữ lại, không còn gắn người dùng). Không xóa quản trị viên cuối cùng."""
    with connect() as c, c.cursor() as cur:
        if _lock_admins(cur) == [user_id]:
            raise ValueError("Không thể xóa quản trị viên cuối cùng.")
        cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        return cur.rowcount > 0
