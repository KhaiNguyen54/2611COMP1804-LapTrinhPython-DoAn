"""Giao diện Streamlit cho tài khoản: đăng nhập/đăng ký/đăng xuất ở thanh bên, đổi mật khẩu, tab quản lý tài khoản (quản trị).

Phiên đăng nhập chỉ nằm trong st.session_state của trình duyệt đang mở: tải lại trang (F5) là phải đăng nhập lại.
Mỗi lần giao diện chạy lại, thông tin người dùng được đọc lại từ MySQL nên đổi vai trò/xóa tài khoản có hiệu lực ngay."""
import os
from secrets import token_hex
from ipaddress import ip_address

import pandas as pd
import streamlit as st

import auth
import db

KEY = "auth_user_id"
TOKEN_KEY = "auth_session_token"
ROLE_LABEL = {"admin": "Quản trị", "user": "Người dùng"}


def current_user():
    """Chỉ trả tài khoản khi phiên vẫn khớp với mật khẩu hiện tại."""
    uid = st.session_state.get(KEY)
    if uid is None:
        return None
    try:
        row = db.get_user(uid)
    except db.DBError:
        return None
    token = st.session_state.get(TOKEN_KEY)
    if row is None or not token or token != row["session_token"]:
        _end_session()
        return None
    return {"user_id": row["user_id"], "username": row["username"], "role": row["role"]}


def _start_session(user):
    st.session_state[KEY] = user["user_id"]
    st.session_state[TOKEN_KEY] = user["session_token"]
    st.rerun()


def _end_session():
    st.session_state.pop(KEY, None)
    st.session_state.pop(TOKEN_KEY, None)


def _password_changed():
    _end_session()
    st.session_state["auth_password_changed"] = True
    st.rerun()


def need_login(action_text: str) -> None:
    st.info(f"Đăng nhập (thanh bên trái) để {action_text}.")


def render_sidebar(db_ok: bool, user) -> None:
    with st.sidebar:
        st.header("Tài khoản")
        if not db_ok:
            st.caption("Cần kết nối MySQL để đăng nhập. Hiện chỉ dùng được các chức năng không cần tài khoản.")
            return
        if st.session_state.pop("auth_password_changed", False):
            st.success("Đã đổi mật khẩu. Hãy đăng nhập lại.")
        if user:
            st.write(f"Đang đăng nhập: **{user['username']}** ({ROLE_LABEL[user['role']]})")
            _change_password_form(user)
            if st.button("Đăng xuất", key="logout"):
                _end_session()
                st.rerun()
            return
        tabs = st.tabs(["Đăng nhập", "Đăng ký"] if auth.registration_open() else ["Đăng nhập"])
        with tabs[0]:
            _login_form()
        if len(tabs) > 1:
            with tabs[1]:
                _register_form()


def _login_source():
    if os.environ.get("TRUST_PROXY_IP") == "1":
        values = st.context.headers.get_all("X-Real-IP")
        if len(values) == 1:
            try:
                return str(ip_address(values[0]))
            except ValueError:
                pass
        return None
    if "auth_source_session" not in st.session_state:
        st.session_state["auth_source_session"] = f"session:{token_hex(16)}"
    return st.session_state["auth_source_session"]


def _allow_auth_attempt():
    source = _login_source()
    if source is None:
        st.error("Không xác định được nguồn kết nối. Hãy kiểm tra cấu hình proxy.")
        return False
    if not auth.allow_source_attempt(source):
        st.error("Nguồn kết nối đã hết lượt đăng nhập hoặc đăng ký. Vui lòng đợi tối đa một phút rồi thử lại.")
        return False
    return True


def _login_form():
    with st.form("form_login"):
        u = st.text_input("Tên đăng nhập", key="login_user", max_chars=30)
        p = st.text_input("Mật khẩu", type="password", key="login_pass", max_chars=auth.PASSWORD_MAX)
        if st.form_submit_button("Đăng nhập"):
            if not _allow_auth_attempt():
                return
            try:
                user = auth.login(u, p, with_session=True)
            except db.DBError as e:
                st.error(f"Lỗi CSDL: {e}")
                return
            if user is None:
                st.error(auth.BAD_LOGIN)
            else:
                _start_session(user)


def _register_form():
    with st.form("form_register"):
        u = st.text_input("Tên đăng nhập", key="reg_user", max_chars=30,
                          help="3–30 ký tự: chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang.")
        p1 = st.text_input("Mật khẩu", type="password", key="reg_pass", max_chars=auth.PASSWORD_MAX,
                           help=f"Ít nhất {auth.PASSWORD_MIN} ký tự.")
        p2 = st.text_input("Nhập lại mật khẩu", type="password", key="reg_pass2", max_chars=auth.PASSWORD_MAX)
        if st.form_submit_button("Tạo tài khoản"):
            if not _allow_auth_attempt():
                return
            if p1 != p2:
                st.error("Hai lần nhập mật khẩu không khớp.")
                return
            try:
                auth.register(u, p1)
            except ValueError as e:
                st.error(str(e))
                return
            except db.DBError as e:
                st.error(f"Lỗi CSDL: {e}")
                return
            try:
                user = auth.login(u, p1, with_session=True)
            except db.DBError:
                user = None
            if user is None:
                st.info("Đã tạo tài khoản. Hãy đăng nhập ở tab Đăng nhập.")
            else:
                _start_session(user)


def _change_password_form(user):
    with st.expander("Đổi mật khẩu"):
        with st.form("form_change_password", clear_on_submit=True):
            old = st.text_input("Mật khẩu hiện tại", type="password", key="pw_old", max_chars=auth.PASSWORD_MAX)
            new = st.text_input("Mật khẩu mới", type="password", key="pw_new", max_chars=auth.PASSWORD_MAX)
            new2 = st.text_input("Nhập lại mật khẩu mới", type="password", key="pw_new2", max_chars=auth.PASSWORD_MAX)
            if st.form_submit_button("Đổi mật khẩu"):
                if new != new2:
                    st.error("Hai lần nhập mật khẩu mới không khớp.")
                    return
                try:
                    auth.change_password(user["user_id"], old, new)
                    _password_changed()
                except ValueError as e:
                    st.error(str(e))
                except db.DBError as e:
                    st.error(f"Lỗi CSDL: {e}")


# ------------------------------------------------------------------ tab quản lý tài khoản (quản trị)
def render_accounts(user) -> None:
    st.subheader("Quản lý tài khoản")
    if not auth.can(user, "manage_users"):          # kiểm tra lại dù tab chỉ hiện cho quản trị
        st.error("Chỉ quản trị viên mới dùng được mục này.")
        return
    rows = db.list_users()
    df = pd.DataFrame(rows).rename(columns={"user_id": "Mã", "username": "Tên đăng nhập", "role": "Vai trò",
                                            "failed_logins": "Sai liên tiếp", "last_login": "Đăng nhập gần nhất",
                                            "created_at": "Tạo lúc", "locked": "Đang khóa"})
    df["Đang khóa"] = df["Đang khóa"].astype(bool)
    st.dataframe(df, hide_index=True)
    by_id = {r["user_id"]: r for r in rows}
    uid = st.selectbox("Chọn tài khoản", list(by_id), format_func=lambda i: f"{by_id[i]['username']} (mã {i})", key="acc_pick")
    target = by_id[uid]
    c1, c2 = st.columns(2)
    with c1.form("form_acc_role"):
        role = st.selectbox("Vai trò", list(db.ROLES), index=list(db.ROLES).index(target["role"]),
                            format_func=ROLE_LABEL.get, key="acc_role")
        if st.form_submit_button("Đổi vai trò"):
            try:
                if db.set_role(uid, role):
                    st.success("Đã đổi vai trò.")
                else:
                    st.info("Không có tài khoản nào thay đổi vai trò.")
            except ValueError as e:
                st.error(str(e))
    with c2.form("form_acc_pw", clear_on_submit=True):
        pw = st.text_input("Mật khẩu mới (cũng mở khóa tài khoản)", type="password", key="acc_pw", max_chars=auth.PASSWORD_MAX)
        if st.form_submit_button("Đặt lại mật khẩu"):
            try:
                auth.admin_set_password(uid, pw)
                if uid == user["user_id"]:
                    _password_changed()
                st.success("Đã đặt lại mật khẩu.")
            except ValueError as e:
                st.error(str(e))
    confirm = st.checkbox(f"Tôi xác nhận xóa tài khoản {target['username']}", key=f"acc_confirm_{uid}")
    if st.button("Xóa tài khoản", disabled=not confirm, key=f"acc_del_{uid}"):
        try:
            if db.delete_user(uid):
                st.success("Đã xóa.")
            else:
                st.warning("Tài khoản không còn tồn tại.")
            if uid == user["user_id"]:
                _end_session()
                st.rerun()
        except ValueError as e:
            st.error(str(e))
