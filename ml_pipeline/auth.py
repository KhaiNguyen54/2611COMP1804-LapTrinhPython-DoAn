"""Tài khoản người dùng: băm mật khẩu, kiểm tra đầu vào, đăng ký, giới hạn đăng nhập và phân quyền.

Quy ước bảo mật:
- Mật khẩu không bao giờ được lưu hay ghi log dạng thô; chỉ lưu băm PBKDF2-HMAC-SHA256 kèm muối ngẫu nhiên riêng cho từng tài khoản.
- Đăng nhập thất bại luôn trả cùng một thông điệp (không lộ tên đăng nhập nào tồn tại) và tốn thời gian băm như nhau.
- Giới hạn lượt thử theo nguồn. Khi tài khoản đang trong thời gian chờ, mật khẩu đúng vẫn được chấp nhận.
- Việc kiểm tra quyền dùng `can()`; giao diện phải gọi trước mỗi thao tác ghi.
"""
import functools
import hashlib
import hmac
import os
import re
import secrets
from collections import OrderedDict
from threading import Lock
from time import monotonic

import db

ALGORITHM = "pbkdf2_sha256"
DEFAULT_ITERATIONS = 600_000      # khuyến nghị OWASP cho PBKDF2-HMAC-SHA256; kiểm thử hạ xuống cho nhanh
ITERATIONS = DEFAULT_ITERATIONS
MAX_ITERATIONS = 2_000_000
MAX_ATTEMPTS = 5
MAX_WAIT_SECONDS = 30
SOURCE_WINDOW_SECONDS = 60
SOURCE_ATTEMPTS = 30
_source_windows = OrderedDict()
_source_lock = Lock()
PASSWORD_MIN, PASSWORD_MAX = 8, 128
BAD_LOGIN = "Thông tin đăng nhập không hợp lệ hoặc đã vượt giới hạn thử. Vui lòng thử lại sau."
_USERNAME_RE = re.compile(r"[a-z0-9_.-]{3,30}")
_COMMON = {"12345678", "123456789", "1234567890", "password", "password1", "qwertyui", "11111111", "matkhau123",
           "iloveyou", "abc12345", "admin123", "admin1234", "password123", "password1234", "qwerty123",
           "qwerty1234", "letmein123", "welcome123", "changeme", "123456789a", "00000000", "88888888"}

# hành động -> các vai trò được phép (khách chưa đăng nhập không có vai trò nào)
PERMISSIONS = {
    "save_prediction": ("user", "admin"),
    "save_model": ("user", "admin"),
    "fetch_online": ("admin",),
    "add_house": ("user", "admin"),
    "edit_own_house": ("user", "admin"),       # nhà do chính mình thêm
    "delete_own_house": ("user", "admin"),
    "edit_house": ("admin",),                  # nhà bất kỳ, kể cả dữ liệu gốc
    "delete_house": ("admin",),
    "view_all_predictions": ("admin",),
    "manage_users": ("admin",),
}


def can(user, action: str) -> bool:
    """`user` là dict có khóa 'role' hoặc None (khách). Hành động lạ bị từ chối."""
    return bool(user) and user.get("role") in PERMISSIONS.get(action, ())


def registration_open() -> bool:
    return os.environ.get("ALLOW_REGISTRATION", "0").strip() == "1"


# ---------------------------------------------------------------- băm mật khẩu
def hash_password(password: str, iterations: int = None) -> str:
    iterations = iterations or ITERATIONS
    if not 1 <= iterations <= MAX_ITERATIONS:
        raise ValueError("Số vòng băm mật khẩu không hợp lệ.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{ALGORITHM}${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, it, salt, digest = stored.split("$")
        if algo != ALGORITHM or len(it) > len(str(MAX_ITERATIONS)) or len(salt) != 32 or len(digest) != 64:
            return False
        iterations = int(it)
        if not 1 <= iterations <= MAX_ITERATIONS:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations)
        return hmac.compare_digest(dk, bytes.fromhex(digest))
    except (ValueError, AttributeError, TypeError, OverflowError):
        return False


@functools.lru_cache(maxsize=1)
def _dummy_hash() -> str:
    return hash_password("dummy-password-for-timing")


# ---------------------------------------------------------------- kiểm tra đầu vào
def normalize_username(username: str) -> str:
    return (username or "").strip().lower()


def validate_username(username: str) -> str:
    """Trả về tên đã chuẩn hóa (chữ thường) hoặc ném ValueError với thông điệp dễ hiểu."""
    u = normalize_username(username)
    if not _USERNAME_RE.fullmatch(u):
        raise ValueError("Tên đăng nhập gồm 3–30 ký tự: chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang.")
    return u


def validate_password(password: str, username: str = "") -> None:
    if not isinstance(password, str) or len(password) < PASSWORD_MIN:
        raise ValueError(f"Mật khẩu cần ít nhất {PASSWORD_MIN} ký tự.")
    if len(password) > PASSWORD_MAX:
        raise ValueError(f"Mật khẩu tối đa {PASSWORD_MAX} ký tự.")
    if password.lower() in _COMMON or (username and password.lower() == normalize_username(username)):
        raise ValueError("Mật khẩu quá dễ đoán. Hãy chọn mật khẩu khác.")


# ---------------------------------------------------------------- đăng ký / đăng nhập
def register(username: str, password: str, role: str = "user") -> int:
    u = validate_username(username)
    validate_password(password, u)
    return db.create_user(u, hash_password(password), role)


def _public(row: dict) -> dict:
    return {"user_id": row["user_id"], "username": row["username"], "role": row["role"]}


def allow_source_attempt(source: str | None) -> bool:
    """Giới hạn lượt gửi form theo IP tin cậy hoặc mã phiên do máy chủ cấp."""
    if not source:
        return False
    with _source_lock:
        now = monotonic()
        while _source_windows and next(iter(_source_windows.values()))[0] <= now:
            _source_windows.popitem(last=False)
        if source not in _source_windows:
            if len(_source_windows) >= 4096:
                return False
            _source_windows[source] = (now + SOURCE_WINDOW_SECONDS, 0)
        expiry, used = _source_windows[source]
        if used >= SOURCE_ATTEMPTS:
            return False
        _source_windows[source] = (expiry, used + 1)
        return True


def login(username: str, password: str, *, with_session: bool = False):
    """Xác thực mật khẩu. Giao diện có thể lấy thêm dấu vết của mật khẩu vừa được xác thực."""
    u = normalize_username(username)
    row = db.get_user_by_name(u) if _USERNAME_RE.fullmatch(u) and isinstance(password, str) and len(password) <= PASSWORD_MAX else None
    if row is None:
        verify_password(password if isinstance(password, str) else "", _dummy_hash())   # tốn thời gian như trường hợp có tài khoản
        return None
    ok = verify_password(password, row["password_hash"])
    if not ok:
        if not row["locked"]:
            db.record_login_failure(row["user_id"], MAX_ATTEMPTS, MAX_WAIT_SECONDS)
        return None
    db.record_login_success(row["user_id"])
    user = _public(row)
    if with_session:
        user["session_token"] = hashlib.sha256(row["password_hash"].encode("utf-8")).hexdigest()
    return user


def change_password(user_id: int, old_password: str, new_password: str) -> None:
    """Người dùng tự đổi mật khẩu: phải nhập đúng mật khẩu cũ. Lỗi -> ValueError."""
    row = db.get_user(user_id)
    if row is None:
        raise ValueError("Tài khoản không còn tồn tại.")
    full = db.get_user_by_name(row["username"])
    if full is None or full["user_id"] != user_id or not verify_password(old_password or "", full["password_hash"]):
        raise ValueError("Mật khẩu hiện tại không đúng.")
    validate_password(new_password, row["username"])
    if not db.set_password_hash(user_id, hash_password(new_password), expected_hash=full["password_hash"]):
        raise ValueError("Mật khẩu đã thay đổi. Hãy đăng nhập lại.")


def admin_set_password(user_id: int, new_password: str) -> None:
    """Quản trị đặt lại mật khẩu cho người khác (không cần mật khẩu cũ)."""
    row = db.get_user(user_id)
    if row is None:
        raise ValueError("Tài khoản không tồn tại.")
    validate_password(new_password, row["username"])
    if not db.set_password_hash(user_id, hash_password(new_password)):
        raise ValueError("Tài khoản không còn tồn tại.")


def ensure_admin(username: str, password: str) -> str:
    """Tạo quản trị viên đầu tiên (dùng khi khởi tạo/triển khai). Đã có tài khoản trùng tên thì không đổi gì.
    Trả về 'created' hoặc 'exists'. Dữ liệu sai -> ValueError."""
    u = validate_username(username)
    validate_password(password, u)
    existing = db.get_user_by_name(u)
    if existing:
        if existing["role"] != "admin":
            raise ValueError("ADMIN_USERNAME trùng tài khoản thường. Hãy chọn tên quản trị khác.")
        return "exists"
    db.create_user(u, hash_password(password), "admin")
    return "created"
