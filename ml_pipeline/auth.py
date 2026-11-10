"""Tài khoản người dùng: băm mật khẩu, kiểm tra đầu vào, đăng ký, đăng nhập (có khóa tạm khi sai nhiều lần), phân quyền.

Quy ước bảo mật:
- Mật khẩu không bao giờ được lưu hay ghi log dạng thô; chỉ lưu băm PBKDF2-HMAC-SHA256 kèm muối ngẫu nhiên riêng cho từng tài khoản.
- Đăng nhập thất bại luôn trả cùng một thông điệp (không lộ tên đăng nhập nào tồn tại) và tốn thời gian băm như nhau.
- Sai MAX_ATTEMPTS lần liên tiếp thì khóa tài khoản LOCK_MINUTES phút.
- Việc kiểm tra quyền dùng `can()`; giao diện phải gọi trước mỗi thao tác ghi.
"""
import functools
import hashlib
import hmac
import os
import re
import secrets

import db

ALGORITHM = "pbkdf2_sha256"
DEFAULT_ITERATIONS = 600_000      # khuyến nghị OWASP cho PBKDF2-HMAC-SHA256; kiểm thử hạ xuống cho nhanh
ITERATIONS = DEFAULT_ITERATIONS
MAX_ATTEMPTS = 5
LOCK_MINUTES = 5
PASSWORD_MIN, PASSWORD_MAX = 8, 128
BAD_LOGIN = "Sai tên đăng nhập hoặc mật khẩu, hoặc tài khoản đang bị khóa tạm thời. Thử lại sau vài phút."
_USERNAME_RE = re.compile(r"[a-z0-9_.-]{3,30}")
_COMMON = {"12345678", "123456789", "1234567890", "password", "password1", "qwertyui", "11111111", "matkhau123",
           "iloveyou", "abc12345", "admin123", "admin1234"}

# hành động -> các vai trò được phép (khách chưa đăng nhập không có vai trò nào)
PERMISSIONS = {
    "save_prediction": ("user", "admin"),
    "save_model": ("user", "admin"),
    "fetch_online": ("user", "admin"),         # máy chủ tự tải địa chỉ do người dùng nhập, nên cần đăng nhập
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
    return os.environ.get("ALLOW_REGISTRATION", "1").strip().lower() not in ("0", "false", "no", "off")


# ---------------------------------------------------------------- băm mật khẩu
def hash_password(password: str, iterations: int = None) -> str:
    iterations = iterations or ITERATIONS
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{ALGORITHM}${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, it, salt, digest = stored.split("$")
        if algo != ALGORITHM:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(dk, bytes.fromhex(digest))
    except (ValueError, AttributeError, TypeError):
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


def login(username: str, password: str):
    """Trả về dict {user_id, username, role} nếu đúng, ngược lại None (không phân biệt lý do)."""
    u = normalize_username(username)
    row = db.get_user_by_name(u) if _USERNAME_RE.fullmatch(u) and isinstance(password, str) and len(password) <= PASSWORD_MAX else None
    if row is None:
        verify_password(password if isinstance(password, str) else "", _dummy_hash())   # tốn thời gian như trường hợp có tài khoản
        return None
    ok = verify_password(password, row["password_hash"])
    if row["locked"]:
        return None                                   # đang khóa: từ chối kể cả khi đúng mật khẩu, không đổi bộ đếm
    if not ok:
        db.record_login_failure(row["user_id"], MAX_ATTEMPTS, LOCK_MINUTES)
        return None
    db.record_login_success(row["user_id"])
    return _public(row)


def change_password(user_id: int, old_password: str, new_password: str) -> None:
    """Người dùng tự đổi mật khẩu: phải nhập đúng mật khẩu cũ. Lỗi -> ValueError."""
    row = db.get_user(user_id)
    if row is None:
        raise ValueError("Tài khoản không còn tồn tại.")
    full = db.get_user_by_name(row["username"])
    if not verify_password(old_password or "", full["password_hash"]):
        raise ValueError("Mật khẩu hiện tại không đúng.")
    validate_password(new_password, row["username"])
    db.set_password_hash(user_id, hash_password(new_password))


def admin_set_password(user_id: int, new_password: str) -> None:
    """Quản trị đặt lại mật khẩu cho người khác (không cần mật khẩu cũ)."""
    row = db.get_user(user_id)
    if row is None:
        raise ValueError("Tài khoản không tồn tại.")
    validate_password(new_password, row["username"])
    db.set_password_hash(user_id, hash_password(new_password))


def ensure_admin(username: str, password: str) -> str:
    """Tạo quản trị viên đầu tiên (dùng khi khởi tạo/triển khai). Đã có tài khoản trùng tên thì không đổi gì.
    Trả về 'created' hoặc 'exists'. Dữ liệu sai -> ValueError."""
    u = validate_username(username)
    validate_password(password, u)
    if db.get_user_by_name(u):
        return "exists"
    db.create_user(u, hash_password(password), "admin")
    return "created"
