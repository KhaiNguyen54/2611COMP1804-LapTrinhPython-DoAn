"""Giao diện Streamlit cho cơ sở dữ liệu: quản lý nhà (thêm/xem/sửa/xóa, tìm kiếm, lọc) và lịch sử dự đoán."""
import datetime as dt
from contextlib import contextmanager

import pandas as pd
import streamlit as st

import auth
import db
import ui_auth
from validation import HOUSE_LIMITS, PROPERTY_TYPES, SALE_DATE_MAX, SALE_DATE_MIN, house_warnings

HOUSE_COLUMNS = {"house_id": "Mã", "suburb": "Suburb", "property_type": "Loại", "rooms": "Phòng", "bathroom": "Tắm",
                 "car": "Xe", "landsize": "Đất (m²)", "building_area": "Xây dựng (m²)", "year_built": "Năm xây",
                 "sale_date": "Ngày bán", "price": "Giá (AUD)", "address": "Địa chỉ", "note": "Ghi chú", "creator": "Người thêm"}
PRED_COLUMNS = {"prediction_id": "Mã", "created_at": "Thời điểm", "suburb": "Suburb", "property_type": "Loại",
                "rooms": "Phòng", "sale_month": "Tháng", "sale_year": "Năm", "predicted_price": "Dự đoán (AUD)",
                "price_low": "Cận dưới", "price_high": "Cận trên", "actual_price": "Giá thực tế", "model_version": "Mô hình"}
UNKNOWN = "Không rõ"


@st.cache_data(ttl=5, show_spinner=False)
def check_database():
    return db.check()


def db_gate(status: tuple, key: str) -> bool:
    """Hiện hướng dẫn nếu chưa dùng được MySQL; trả True khi sẵn sàng. `key` khác nhau cho mỗi nơi gọi."""
    ok, msg = status
    if not ok:
        st.warning(msg + " Xem hướng dẫn trong docs/03_CoSoDuLieu.md.")
        if st.button("Thử kết nối lại", key=key):
            check_database.clear()
            st.rerun()
    return ok


@contextmanager
def database_view():
    try:
        yield
    except db.DBError:
        db_gate((False, "MySQL không hoàn tất yêu cầu. Hãy thử kết nối lại."), "retry_database_view")


def _notify(done: bool, ok_msg: str, miss_msg: str) -> None:
    """Báo thành công khi thao tác có tác dụng, ngược lại báo cảnh báo."""
    if done:
        st.success(ok_msg)
    else:
        st.warning(miss_msg)


def _frame(rows, mapping) -> pd.DataFrame:
    return pd.DataFrame(rows).reindex(columns=list(mapping)).rename(columns=mapping)


def _page_picker(total: int, size: int, key: str = None):
    """Ô chọn trang cho `total` dòng, mỗi trang `size` dòng. Trả (trang, tổng số trang)."""
    pages = max((total + size - 1) // size, 1)
    return st.number_input("Trang", 1, pages, 1, key=key), pages


def _opt_choice(label, d, key, upto, container):
    cur = d.get(key)
    opts = [UNKNOWN] + list(range(0 if key == "car" else 1, upto + 1))
    idx = opts.index(cur) if cur in opts else 0
    v = container.selectbox(label, opts, index=idx)
    return None if v == UNKNOWN else int(v)


def _opt_number(label, d, key, container, *, max_value, step):
    number = type(step)
    v = container.number_input(label + " (0 = không rõ)", number(0), max_value, number(d.get(key) or 0), step=step)
    return None if v == 0 else v


def house_fields(suburbs: list, d: dict) -> dict:
    """Các ô nhập của một căn nhà (dùng trong st.form). Trả về dict giá trị."""
    c1, c2, c3 = st.columns(3)
    sub_idx = suburbs.index(d["suburb"]) if d.get("suburb") in suburbs else 0
    suburb = c1.selectbox("Suburb", suburbs, index=sub_idx)
    types = list(PROPERTY_TYPES)
    ptype = c2.selectbox("Loại nhà", types, index=types.index(d.get("property_type", "h")), format_func=PROPERTY_TYPES.get)
    rooms = c3.number_input("Số phòng", *HOUSE_LIMITS["rooms"], int(d.get("rooms") or 3))
    c4, c5, c6 = st.columns(3)
    bathroom = _opt_choice("Phòng tắm", d, "bathroom", HOUSE_LIMITS["bathroom"][1], c4)
    car = _opt_choice("Chỗ đậu xe", d, "car", HOUSE_LIMITS["car"][1], c5)
    year = _opt_number("Năm xây", d, "year_built", c6, max_value=HOUSE_LIMITS["year_built"][1], step=1)
    c7, c8 = st.columns(2)
    land = _opt_number("Đất (m²)", d, "landsize", c7, max_value=float(HOUSE_LIMITS["landsize"][1]), step=10.0)
    bld = _opt_number("Xây dựng (m²)", d, "building_area", c8, max_value=float(HOUSE_LIMITS["building_area"][1]), step=5.0)
    c9, c10 = st.columns(2)
    current_date = d.get("sale_date") or min(dt.date.today(), SALE_DATE_MAX)
    sale_date = c9.date_input("Ngày bán", current_date, min_value=min(SALE_DATE_MIN, current_date),
                              max_value=max(SALE_DATE_MAX, current_date))
    price = c10.number_input("Giá bán (AUD)", 0, HOUSE_LIMITS["price"][1], int(d.get("price") or 0), step=10_000)
    address = st.text_input("Địa chỉ (tùy chọn)", d.get("address") or "", max_chars=120)
    note = st.text_input("Ghi chú (tùy chọn)", d.get("note") or "", max_chars=255)
    data = {"suburb": suburb, "property_type": ptype, "rooms": rooms, "bathroom": bathroom, "car": car,
            "landsize": land, "building_area": bld, "year_built": year, "sale_date": sale_date,
            "price": price, "address": address, "note": note}
    for note in house_warnings(data):
        st.warning(note)
    return data


# ------------------------------------------------------------------ quản lý nhà
def render_houses(user, db_status):
    """Khách: chỉ xem/tìm kiếm. Người dùng đăng nhập: thêm nhà, sửa/xóa nhà do mình thêm. Quản trị: sửa/xóa mọi nhà."""
    st.subheader("Quản lý dữ liệu nhà")
    if not db_gate(db_status, "retry_houses"):
        return
    suburbs = [s["suburb"] for s in db.list_suburbs()]
    modes = ["Danh sách / tìm kiếm"]
    if auth.can(user, "add_house"):
        modes.append("Thêm")
    if any(auth.can(user, a) for a in ("edit_own_house", "delete_own_house", "edit_house", "delete_house")):
        modes.append("Sửa / Xóa")
    if len(modes) == 1:
        ui_auth.need_login("thêm nhà mới")
    mode = st.radio("Thao tác", modes, horizontal=True, key="house_mode") if len(modes) > 1 else modes[0]
    if mode == "Danh sách / tìm kiếm":
        _house_list(suburbs, user)
    elif mode == "Thêm":
        _house_add(suburbs, user)
    else:
        _house_edit(suburbs, user)


def _house_list(suburbs, user=None):
    with st.expander("Bộ lọc", expanded=True):
        c1, c2 = st.columns(2)
        sel_sub = c1.multiselect("Suburb", suburbs)
        sel_type = c2.multiselect("Loại nhà", list(PROPERTY_TYPES), format_func=PROPERTY_TYPES.get)
        c3, c4 = st.columns(2)
        pmin = c3.number_input("Giá từ (AUD)", 0, 100_000_000, 0, step=50_000)
        pmax = c4.number_input("Giá đến (AUD, 0 = không giới hạn)", 0, 100_000_000, 0, step=50_000)
        c5, c6 = st.columns(2)
        rooms = c5.slider("Số phòng", 1, 20, (1, 20))
        dr = c6.date_input("Ngày bán", value=(), help="Chọn một ngày hoặc khoảng ngày. Để trống để xem tất cả.")
        kw = st.text_input("Tìm theo từ khóa (địa chỉ, ghi chú, suburb)")
        mine = st.checkbox("Chỉ nhà do tôi thêm", key="house_mine") if user else False
        c7, c8 = st.columns(2)
        order = c7.selectbox("Sắp xếp", list(db.ORDERS))
        size = c8.selectbox("Số dòng mỗi trang", [10, 20, 50, 100], index=1)
    filters = {"suburbs": sel_sub, "types": sel_type, "price_min": pmin or None, "price_max": pmax or None,
               "rooms_min": rooms[0] if rooms[0] > 1 else None, "rooms_max": rooms[1] if rooms[1] < 20 else None,
               "keyword": kw.strip(), "created_by": user["user_id"] if mine else None}
    if dr:
        filters["date_from"], filters["date_to"] = dr[0], dr[-1]
    total = db.count_houses(filters)
    overall = db.count_houses() if any(filters.values()) else total
    page, pages = _page_picker(total, size)
    rows, _ = db.search_houses(filters, order, page, size, total=total)
    st.caption(f"{total:,} nhà khớp bộ lọc (tổng {overall:,}). Trang {page}/{pages}.")
    if rows:
        st.dataframe(_frame(rows, HOUSE_COLUMNS), hide_index=True)
    else:
        st.info("Không có nhà nào khớp bộ lọc.")


def _house_add(suburbs, user=None):
    with st.form("form_add_house", clear_on_submit=False):
        data = house_fields(suburbs, {})
        if st.form_submit_button("Thêm nhà"):
            if not auth.can(user, "add_house"):
                st.error("Bạn cần đăng nhập để thêm nhà.")
                return
            try:
                new_id = db.add_house(data, created_by=user["user_id"])
                st.success(f"Đã thêm nhà mã {new_id}.")
            except ValueError as e:
                st.error(str(e))
            except db.DBError as e:
                st.error(f"Lỗi CSDL: {e}")


def _house_access(house: dict, user) -> tuple:
    mine = user is not None and house["created_by"] == user["user_id"]
    can_edit = auth.can(user, "edit_house") or (mine and auth.can(user, "edit_own_house"))
    can_delete = auth.can(user, "delete_house") or (mine and auth.can(user, "delete_own_house"))
    return can_edit, can_delete


def _house_delete(hid: int, user, can_delete: bool) -> None:
    confirm = st.checkbox(f"Tôi xác nhận xóa nhà mã {hid}", key=f"confirm_del_{hid}")
    if st.button("Xóa nhà", disabled=not (confirm and can_delete), key=f"del_{hid}"):
        try:
            done = (db.admin_delete_house(hid) if auth.can(user, "delete_house") else
                    db.delete_house(hid, owner_id=user["user_id"]))
            _notify(done, "Đã xóa.", "Nhà này không còn tồn tại.")
        except db.DBError as e:
            st.error(f"Lỗi CSDL: {e}")


def _house_edit(suburbs, user=None):
    stats = db.house_stats()
    hid = int(st.number_input("Mã nhà cần sửa/xóa", 1, 2_000_000_000, 1, step=1))
    house = db.get_house(hid)
    if not house:
        st.info(f"Không có nhà mã {hid} (tổng {stats['n']:,} nhà). Xem mã ở tab Danh sách.")
        return
    can_edit, can_delete = _house_access(house, user)
    if not (can_edit or can_delete):
        st.info("Bạn chỉ sửa hoặc xóa được nhà do chính bạn thêm. Nhà này là dữ liệu gốc hoặc do người khác thêm.")
        return
    with st.form(f"form_edit_house_{hid}"):
        data = house_fields(suburbs, house)
        if st.form_submit_button("Cập nhật", disabled=not can_edit):
            try:
                done = (db.admin_update_house(hid, data) if auth.can(user, "edit_house") else
                        db.update_house(hid, data, owner_id=user["user_id"]))
                _notify(done, "Đã cập nhật.", "Không có bản ghi nào thay đổi.")
            except ValueError as e:
                st.error(str(e))
            except db.DBError as e:
                st.error(f"Lỗi CSDL: {e}")
    st.divider()
    _house_delete(hid, user, can_delete)


# ------------------------------------------------------------------ lịch sử dự đoán
def _history_actions(rows: list, owner: int, is_admin: bool) -> None:
    st.markdown("**Cập nhật giá thực tế hoặc xóa một lượt**")
    pid = int(st.number_input("Mã lượt dự đoán", 1, 2_000_000_000, int(rows[0]["prediction_id"]), step=1, key="hist_id"))
    a, b = st.columns(2)
    with a.form("form_actual"):
        actual = st.number_input("Giá thực tế (AUD, 0 = xóa giá)", 0, 100_000_000, 0, step=10_000)
        if st.form_submit_button("Lưu giá thực tế"):
            try:
                ok = db.admin_set_actual_price(pid, actual or None) if is_admin else db.set_actual_price(pid, actual or None, owner_id=owner)
                _notify(ok, "Đã cập nhật.", f"Không có lượt mã {pid} của bạn.")
            except (ValueError, db.DBError) as e:
                st.error(str(e))
    confirm = b.checkbox(f"Tôi xác nhận xóa lượt mã {pid}", key=f"confirm_delp_{pid}")
    if b.button("Xóa lượt dự đoán", disabled=not confirm, key=f"delp_{pid}"):
        try:
            done = db.admin_delete_prediction(pid) if is_admin else db.delete_prediction(pid, owner_id=owner)
            _notify(done, "Đã xóa.", f"Không có lượt mã {pid} của bạn.")
        except db.DBError as e:
            st.error(str(e))


def render_history(user, db_status):
    """Mỗi người dùng chỉ thấy và sửa được lượt dự đoán của mình; quản trị thấy và sửa được tất cả."""
    st.subheader("Lịch sử dự đoán")
    if not db_gate(db_status, "retry_history"):
        return
    if user is None:
        ui_auth.need_login("lưu và xem lịch sử dự đoán của bạn")
        return
    is_admin = auth.can(user, "view_all_predictions")
    owner = user["user_id"]
    suburbs = [s["suburb"] for s in db.list_suburbs()]
    c1, c2 = st.columns(2)
    flt = c1.selectbox("Lọc theo suburb", [""] + suburbs, format_func=lambda s: s or "Tất cả")
    size = c2.selectbox("Số dòng mỗi trang", [10, 20, 50], index=1, key="hist_size")
    total = db.admin_count_predictions(flt or None) if is_admin else db.count_predictions(flt or None, user_id=owner)
    page, pages = _page_picker(total, size, "hist_page")
    rows, _ = (db.admin_list_predictions(flt or None, page, size, total=total) if is_admin else
               db.list_predictions(flt or None, page, size, user_id=owner, total=total))
    st.caption(f"{total:,} lượt dự đoán{'' if is_admin else ' của bạn'}. Trang {page}/{pages}.")
    if not rows:
        st.info("Chưa có lượt dự đoán nào. Hãy dự đoán ở tab Dự đoán rồi bấm Lưu.")
        return
    cols = dict(PRED_COLUMNS, username="Người dùng") if is_admin else PRED_COLUMNS
    st.dataframe(_frame(rows, cols), hide_index=True)
    _history_actions(rows, owner, is_admin)
