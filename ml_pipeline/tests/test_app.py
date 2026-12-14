"""Kiểm thử luồng giao diện Streamlit (AppTest): có MySQL và khi chưa có MySQL."""
import datetime as dt
import hashlib
import pathlib
from collections import OrderedDict
from concurrent.futures import wait
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

import auth
import db
from conftest import house, make_user

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")


def run(tab="Dự đoán"):
    return run_as(tab=tab)


def run_as(user=None, tab="Dự đoán"):
    """Mở app với phiên đã đăng nhập (đặt sẵn id vào session_state, như sau khi đăng nhập thành công)."""
    from ui_manage import check_database
    check_database.clear()
    at = AppTest.from_file(APP, default_timeout=300)
    at.session_state["studio_workspace_open"] = True
    at.session_state["main_tab"] = tab
    if user:
        at.session_state["auth_user_id"] = user["user_id"]
        at.session_state["auth_session_token"] = db.get_user(user["user_id"])["session_token"]
    return at.run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


def finish_training(at):
    button(at, "Huấn luyện mô hình").click().run()
    job = at.session_state["custom_job"]
    if job:
        finished, _ = wait([job[0]], timeout=300)
        assert finished
        at.run()


def open_tab(at, tab):
    return at.radio(key="main_tab").set_value(tab).run()


def test_melbourne_studio_cover_and_return(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = AppTest.from_file(APP, default_timeout=300).run()
    assert not at.exception and not at.metric
    button(at, "Vào công cụ định giá").click().run()
    assert not at.exception and "AUD" in at.metric[0].value
    at.number_input(key="pred_rooms").set_value(4).run()
    price = at.metric[0].value
    button(at, "Giới thiệu").click().run()
    assert not at.exception and not at.metric
    at.run()
    button(at, "Vào công cụ định giá").click().run()
    assert not at.exception
    assert at.number_input(key="pred_rooms").value == 4
    assert at.metric[0].value == price
    open_tab(at, "Mẫu 3D")
    assert not at.exception
    assert len(at.selectbox(key="architecture_selection").options) == 9


def test_chay_duoc_khi_chua_co_mysql(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    assert not at.exception
    assert "AUD" in at.metric[0].value                         # vẫn dự đoán được
    assert button(at, "Lưu vào lịch sử dự đoán").disabled     # nhưng không lưu được
    open_tab(at, "Quản lý nhà")
    assert any("MySQL" in w.value for w in at.warning)         # và có hướng dẫn rõ ràng


def test_quan_ly_nha_cho_thu_lai_khi_mat_mysql_giua_chung(monkeypatch):
    monkeypatch.setattr(db, "check", lambda: (True, ""))
    suburbs = Mock(side_effect=[db.DBError(2013, "Mất kết nối"), []])
    monkeypatch.setattr(db, "list_suburbs", suburbs)
    monkeypatch.setattr(db, "count_houses", lambda *_: 0)
    monkeypatch.setattr(db, "search_houses", lambda *_, **__: ([], 0))
    at = run("Quản lý nhà")
    assert not at.exception and any("MySQL" in w.value for w in at.warning)
    at.button(key="retry_database_view").click().run()
    assert not at.exception and any("Không có nhà nào" in i.value for i in at.info)


def test_doi_dau_vao_thay_doi_ket_qua(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    p1 = at.metric[0].value
    at.selectbox[0].set_value("Hawthorn").run()
    assert not at.exception and at.metric[0].value != p1
    at.checkbox[1].uncheck().run()                              # bỏ diện tích xây dựng
    assert not at.exception and "AUD" in at.metric[0].value


def test_du_doan_bao_nam_xay_sai_va_so_voi_gia_trung_vi(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    assert any("so với giá trung vị" in caption.value for caption in at.caption)
    at.number_input(key="pred_year_built").set_value(2018).run()
    assert not at.exception and not at.metric
    assert any("Năm xây phải trước hoặc bằng năm bán" in error.value for error in at.error)
    at.number_input(key="pred_sale_year").set_value(2018).run()
    assert not at.exception and "AUD" in at.metric[0].value


def test_luong_du_doan_luu_lich_su(app_users):
    with db.connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM predictions")
    u = make_user()
    at = run()                                                  # khách: không lưu được
    assert not at.exception and button(at, "Lưu vào lịch sử dự đoán").disabled
    assert any("Đăng nhập" in c.value for c in at.caption)
    at = run_as(u)
    assert not at.exception and not button(at, "Lưu vào lịch sử dự đoán").disabled
    button(at, "Lưu vào lịch sử dự đoán").click().run()
    assert not at.exception and any("Đã lưu lượt dự đoán" in s.value for s in at.success)
    rows, total = db.admin_list_predictions()
    assert total == 1 and rows[0]["suburb"] == "Richmond" and rows[0]["price_low"] < rows[0]["predicted_price"] < rows[0]["price_high"]
    assert rows[0]["user_id"] == u["user_id"]                   # lượt dự đoán gắn đúng người dùng


def test_luong_them_sua_xoa_nha(app_users):
    admin = make_user("quan_tri", role="admin")
    n0 = db.house_stats()["n"]
    at = run_as(admin, "Quản lý nhà")
    at.radio(key="house_mode").set_value("Thêm").run()
    price = next(n for n in at.number_input if n.label == "Giá bán (AUD)")
    price.set_value(777_000)
    button(at, "Thêm nhà").click().run()
    assert not at.exception and any("Đã thêm nhà mã" in s.value for s in at.success)
    assert db.house_stats()["n"] == n0 + 1
    new_id = max(r["house_id"] for r in db.search_houses({}, "Mới nhập nhất", 1, 1)[0])
    assert db.get_house(new_id)["price"] == 777_000

    # thêm với giá 0 -> báo lỗi dễ hiểu, không ghi
    price = next(n for n in at.number_input if n.label == "Giá bán (AUD)")
    price.set_value(0)
    button(at, "Thêm nhà").click().run()
    assert any("giá" in e.value.lower() for e in at.error) and db.house_stats()["n"] == n0 + 1

    # sửa
    at.radio(key="house_mode").set_value("Sửa / Xóa").run()
    next(n for n in at.number_input if n.label == "Mã nhà cần sửa/xóa").set_value(new_id).run()
    next(n for n in at.number_input if n.label == "Giá bán (AUD)").set_value(888_000)
    button(at, "Cập nhật").click().run()
    assert not at.exception and db.get_house(new_id)["price"] == 888_000

    # xóa (phải tick xác nhận)
    assert button(at, "Xóa nhà").disabled
    at.checkbox(key=f"confirm_del_{new_id}").check().run()
    button(at, "Xóa nhà").click().run()
    assert db.get_house(new_id) is None and db.house_stats()["n"] == n0


def test_loc_va_phan_trang_tren_giao_dien(app_users):
    at = run("Quản lý nhà")
    at.multiselect[0].set_value(["Hawthorn"]).run()
    expected = db.search_houses({"suburbs": ["Hawthorn"]})[1]
    assert not at.exception and any(f"{expected:,} nhà khớp bộ lọc" in c.value for c in at.caption)
    at.multiselect[0].set_value([]).run()
    at.text_input[0].set_value("khong-co-dia-chi-nay-xyz").run()
    assert any("Không có nhà nào khớp" in i.value for i in at.info)


def test_loc_nha_dung_mot_ngay(app_users):
    selected = dt.date(2017, 5, 20)
    at = run("Quản lý nhà")
    at.date_input[0].set_value((selected,)).run()
    expected = db.count_houses({"date_from": selected, "date_to": selected})
    assert expected > 0
    assert not at.exception and any(f"{expected:,} nhà khớp" in item.value for item in at.caption)


def test_han_muc_dang_nhap_doc_lap_giua_hai_phien(monkeypatch):
    monkeypatch.delenv("TRUST_PROXY_IP", raising=False)
    monkeypatch.setattr(auth, "_source_windows", OrderedDict())
    code = "import streamlit as st\nimport ui_auth\nst.write(ui_auth._login_source())\nui_auth._login_form()"
    first = AppTest.from_string(code).run()
    other = AppTest.from_string(code).run()
    source = first.markdown[0].value
    assert source != other.markdown[0].value
    for _ in range(30):
        assert auth.allow_source_attempt(source)
    login = Mock(return_value=None)
    monkeypatch.setattr(auth, "login", login)
    button(first, "Đăng nhập").click().run()
    assert first.markdown[0].value == source and "hết lượt" in first.error[0].value
    button(other, "Đăng nhập").click().run()
    login.assert_called_once()


def test_tab_phan_tich_hien_nhan_xet_va_bieu_do(monkeypatch):
    from matplotlib import pyplot as plt

    check = Mock(return_value=(False, "Không kết nối MySQL"))
    monkeypatch.setattr(db, "check", check)
    at = run()
    assert not any("Loại nhà" in m.value for m in at.markdown)
    check.assert_called_once()
    figures = plt.get_fignums()
    open_tab(at, "Phân tích dữ liệu")
    assert any("Loại nhà" in m.value for m in at.markdown)
    assert plt.get_fignums() == figures


def test_chuyen_muc_giu_gia_tri_du_doan(monkeypatch):
    monkeypatch.setattr(db, "check", lambda: (False, "MySQL chưa sẵn sàng"))
    at = run()
    at.selectbox(key="pred_suburb").set_value("Hawthorn").run()
    open_tab(at, "Quản lý nhà")
    assert not at.selectbox
    open_tab(at, "Dự đoán")
    assert not at.exception and at.selectbox(key="pred_suburb").value == "Hawthorn"


# ---------------------------------------------------------------- tab "Dữ liệu của bạn"
def test_tai_csv_trung_ten_va_giu_nguon_mau(monkeypatch):
    monkeypatch.setattr(db, "check", lambda: (False, "MySQL chưa sẵn sàng"))
    at = run("Dữ liệu của bạn")
    for price in (100, 200):
        csv = f"rooms,price\n1,{price}\n".encode()
        at.file_uploader[0].set_value(("data.csv", csv, "text/csv")).run()
        assert at.session_state["custom_df"]["price"].iloc[0] == price
    button(at, "Dùng dữ liệu mẫu").click().run()
    at.run()
    assert not at.exception and len(at.session_state["custom_df"]) == 3000


def test_chon_dau_thap_phan_csv_mo_khoa_huan_luyen(monkeypatch):
    monkeypatch.setattr(db, "check", lambda: (False, "MySQL chưa sẵn sàng"))
    at = run("Dữ liệu của bạn")
    rows = "\n".join(f"{i}|2.{i:03}" for i in range(1, 8))
    data = ("rooms|price\n" + rows).encode()
    at.file_uploader[0].set_value(("data.csv", data, "text/csv")).run()
    assert any("dấu phân cách số chưa rõ" in error.value for error in at.error)
    at.selectbox(key="custom_separator").set_value("|").run()
    at.selectbox(key="custom_decimal").set_value(",").run()
    assert not at.exception and not at.error
    assert at.selectbox(key="custom_target").value == "price"
    assert at.session_state["custom_df"].attrs["decimal"] == ","


def test_du_doan_csv_mot_cot_chi_chay_lai_khi_doi_tep_hoac_mo_hinh(monkeypatch):
    import automl
    import pandas as pd

    predict = Mock(return_value=pd.DataFrame({"du_doan": [100.0]}))
    monkeypatch.setattr(automl, "predict_df", predict)
    monkeypatch.setattr(automl, "missing_columns", lambda model, raw: [])
    at = AppTest.from_string("import streamlit as st\nfrom ui_custom import _predict_batch\n_predict_batch(st.session_state.model)")
    at.session_state["model"] = SimpleNamespace(spec={"numeric_in": ["rooms"]})
    at.run()
    at.file_uploader[0].set_value(("data.csv", b"rooms\n2\n", "text/csv")).run()
    assert not at.exception and len(at.get("download_button")) == 1
    at.run()
    assert predict.call_count == 1
    at.file_uploader[0].set_value(("data.csv", b"rooms\n3\n", "text/csv")).run()
    assert predict.call_count == 2
    at.session_state["model"] = SimpleNamespace(spec={"numeric_in": ["rooms"]})
    at.run()
    assert not at.exception and predict.call_count == 3


def test_csv_ket_qua_xuat_o_van_ban_an_toan():
    import csv
    import io
    import pandas as pd
    from ui_custom import _batch_csv

    result = pd.DataFrame({"=tieu_de": ["=1+1", " @ghi_chu", "-12", "\tvan_ban"],
                           "du_doan": [100, 200, 300, 400]})
    rows = list(csv.reader(io.StringIO(_batch_csv(result).decode("utf-8-sig"))))
    assert [row[0] for row in rows] == ["'=tieu_de", "'=1+1", "' @ghi_chu", "-12", "'\tvan_ban"]
    assert [row[1] for row in rows[1:]] == ["100", "200", "300", "400"]


def test_luong_du_lieu_cua_ban_huan_luyen_va_du_doan(app_users, monkeypatch, tmp_path):
    import automl
    monkeypatch.setattr(automl, "MODEL_DIR", tmp_path)
    at = run("Dữ liệu của bạn")                                  # khách vẫn huấn luyện và dự đoán được
    button(at, "Dùng dữ liệu mẫu").click().run()
    assert not at.exception and any("Đã nạp" in s.value for s in at.success)
    assert at.selectbox(key="custom_target").value == "Price"       # tự gợi ý đúng cột giá
    assert at.selectbox(key="custom_time").value == "Date"          # và cột ngày
    finish_training(at)
    assert not at.exception
    assert any("Mô hình tốt nhất" == m.label for m in at.metric)
    assert any("MAE" in m.label for m in at.metric)
    assert any("Giá dự đoán (Price)" == m.label for m in at.metric)   # dự đoán một dòng
    assert not [t for t in at.text_input if t.key == "custom_savename"]   # nhưng khách chưa lưu được mô hình
    assert any("để lưu mô hình" in c.value for c in at.caption)
    assert list(tmp_path.iterdir()) == []


def test_luu_mo_hinh_can_dang_nhap(monkeypatch, tmp_path):
    import automl
    monkeypatch.setattr(automl, "MODEL_DIR", tmp_path)
    user = {"user_id": 1, "username": "nguoi_dung", "role": "user", "session_token": "test-session"}
    monkeypatch.setattr(db, "check", lambda: (True, ""))
    monkeypatch.setattr(db, "get_user", lambda uid: user if uid == user["user_id"] else None)
    monkeypatch.setattr(auth, "login", lambda *_, **__: user)
    at = run("Dữ liệu của bạn")
    button(at, "Dùng dữ liệu mẫu").click().run()
    finish_training(at)
    login(at, user["username"], "mat-khau-tot-1")
    assert not at.exception
    at.text_input(key="custom_savename").set_value("thu nghiem").run()
    button(at, "Lưu mô hình").click().run()
    assert not at.exception and any("Đã lưu mô hình" in s.value for s in at.success)
    assert [s["name"] for s in automl.list_saved(owner_id=user["user_id"])] == ["thu_nghiem"]
    button(at, "Nạp để dự đoán").click().run()
    assert not at.exception and at.session_state["custom_model_owner"] == user["user_id"]
    button(at, "Đăng xuất").click().run()
    assert not at.exception and "custom_model" not in at.session_state


@pytest.mark.parametrize("corrupt", [True, False])
def test_kho_mo_hinh_tach_loi_tep_hong_va_khac_phien_ban(monkeypatch, corrupt):
    from sklearn.exceptions import InconsistentVersionWarning

    import automl
    monkeypatch.setattr(automl, "list_saved", lambda **_: [
        {"name": "thu", "display_name": "Thử", "target": "price", "trained_at": "", "mae": 0},
    ])

    def load(*_, **__):
        if corrupt:
            raise ValueError("Tệp mô hình bị hỏng hoặc không đúng định dạng.")
        raise InconsistentVersionWarning(estimator_name="Ridge", current_sklearn_version="2.0",
                                         original_sklearn_version="1.0")

    monkeypatch.setattr(automl, "load", load)
    at = AppTest.from_string("from ui_custom import _saved_models\n_saved_models({'user_id': 1, 'role': 'user'})").run()
    button(at, "Nạp để dự đoán").click().run()
    expected = "Tệp mô hình bị hỏng" if corrupt else "phiên bản scikit-learn khác"
    assert not at.exception and expected in at.error[0].value


def test_khach_khong_xem_mo_hinh_da_luu(monkeypatch):
    import automl

    listing = Mock()
    monkeypatch.setattr(automl, "list_saved", listing)
    monkeypatch.setattr(db, "check", lambda: (True, ""))
    at = run("Dữ liệu của bạn")
    at.session_state["custom_model"] = object()
    at.session_state["custom_model_owner"] = 1
    at.run()
    assert not at.exception and at.session_state["custom_model"] is None
    listing.assert_not_called()


def test_du_lieu_cua_ban_chon_cot_khong_phai_so_bao_loi_de_hieu(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run("Dữ liệu của bạn")
    button(at, "Dùng dữ liệu mẫu").click().run()
    at.multiselect(key="custom_drop").set_value(["Rooms", "Distance", "Bathroom", "Car", "Landsize", "BuildingArea", "YearBuilt",
                                                 "Lattitude", "Longtitude", "Propertycount", "Postcode", "Bedroom2", "Type",
                                                 "Suburb", "Method", "SellerG", "Regionname", "CouncilArea", "Address", "Date"]).run()
    finish_training(at)
    assert not at.exception and at.error and any("đặc trưng" in e.value for e in at.error)


# ---------------------------------------------------------------- tài khoản trên giao diện
def tab_labels(at):
    return at.radio(key="main_tab").options + [t.label for t in at.tabs]


def login(at, name, pw):
    at.text_input(key="login_user").set_value(name)
    at.text_input(key="login_pass").set_value(pw)
    button(at, "Đăng nhập").click().run()
    return at


def test_khach_chi_xem_duoc_nha_va_khong_thay_tab_tai_khoan(app_users):
    at = run("Quản lý nhà")
    assert not at.exception and "Tài khoản" not in tab_labels(at)
    assert "house_mode" not in [r.key for r in at.radio]             # không có Thêm / Sửa / Xóa
    assert any("Đăng nhập" in i.value and "thêm nhà" in i.value for i in at.info)
    open_tab(at, "Lịch sử dự đoán")
    assert any("Đăng nhập" in i.value and "lịch sử" in i.value for i in at.info)


def test_dang_nhap_dung_sai_tren_giao_dien(app_users):
    u = make_user()
    at = login(run(), u["username"], "sai-mat-khau")
    assert not at.exception and any(auth.BAD_LOGIN in e.value for e in at.error)
    assert "auth_user_id" not in at.session_state
    at = login(run(), u["username"], u["password"])
    assert not at.exception and at.session_state["auth_user_id"] == u["user_id"]
    assert any(u["username"] in m.value and "Người dùng" in m.value for m in at.sidebar.markdown)
    button(at, "Đăng xuất").click().run()                            # đăng xuất
    assert not at.exception and "auth_user_id" not in at.session_state


def test_dang_ky_tren_giao_dien_tu_dang_nhap_va_bao_loi_de_hieu(app_users, monkeypatch):
    monkeypatch.setenv("ALLOW_REGISTRATION", "1")
    at = run()
    at.text_input(key="reg_user").set_value("Nguoi_Moi")
    at.text_input(key="reg_pass").set_value("mat-khau-tot-1")
    at.text_input(key="reg_pass2").set_value("khac-hoan-toan-2")
    button(at, "Tạo tài khoản").click().run()
    assert any("không khớp" in e.value for e in at.error) and db.get_user_by_name("nguoi_moi") is None
    at.text_input(key="reg_pass").set_value("ngan")
    at.text_input(key="reg_pass2").set_value("ngan")
    button(at, "Tạo tài khoản").click().run()
    assert any("ít nhất" in e.value for e in at.error) and db.get_user_by_name("nguoi_moi") is None
    at.text_input(key="reg_pass").set_value("mat-khau-tot-1")
    at.text_input(key="reg_pass2").set_value("mat-khau-tot-1")
    button(at, "Tạo tài khoản").click().run()
    assert not at.exception and db.get_user_by_name("nguoi_moi")["role"] == "user"
    assert at.session_state["auth_user_id"] == db.get_user_by_name("nguoi_moi")["user_id"]


def test_tat_dang_ky_tu_do(app_users, monkeypatch):
    monkeypatch.setenv("ALLOW_REGISTRATION", "0")
    at = run()
    assert "Đăng ký" not in tab_labels(at) and not [t for t in at.text_input if t.key == "reg_user"]


def test_nguoi_dung_thuong_chi_them_duoc_nha_va_chi_thay_lich_su_cua_minh(app_users):
    a, b = make_user("nguoi_a"), make_user("nguoi_b")
    with db.connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM predictions")
    for u in (a, b):                                             # mỗi người lưu một lượt qua giao diện
        at = run_as(u)
        button(at, "Lưu vào lịch sử dự đoán").click().run()
    at = run_as(a, "Quản lý nhà")
    assert "Tài khoản" not in tab_labels(at)
    assert at.radio(key="house_mode").options == ["Danh sách / tìm kiếm", "Thêm", "Sửa / Xóa"]   # Sửa / Xóa chỉ với nhà của mình
    open_tab(at, "Lịch sử dự đoán")
    assert any("1 lượt dự đoán của bạn" in c.value for c in at.caption)
    other = db.list_predictions(user_id=b["user_id"])[0][0]["prediction_id"]
    at.number_input(key="hist_id").set_value(other).run()
    at.checkbox(key=f"confirm_delp_{other}").check().run()
    button(at, "Xóa lượt dự đoán").click().run()                   # cố xóa lượt của người khác
    assert any("của bạn" in w.value for w in at.warning)
    assert db.admin_list_predictions()[1] == 2                          # vẫn còn nguyên


def test_quan_tri_thay_tat_ca_va_quan_ly_tai_khoan(app_users):
    admin, user = make_user("quan_tri", role="admin"), make_user("nguoi_dung")
    at = run_as(admin, "Quản lý nhà")
    assert not at.exception and "Tài khoản" in tab_labels(at)
    assert at.radio(key="house_mode").options == ["Danh sách / tìm kiếm", "Thêm", "Sửa / Xóa"]
    # đổi vai trò người dùng
    open_tab(at, "Tài khoản")
    at.selectbox(key="acc_pick").set_value(user["user_id"]).run()
    at.selectbox(key="acc_role").set_value("admin")
    button(at, "Đổi vai trò").click().run()
    assert not at.exception and db.get_user(user["user_id"])["role"] == "admin"
    # đặt lại mật khẩu
    at.text_input(key="acc_pw").set_value("mat-khau-moi-2")
    button(at, "Đặt lại mật khẩu").click().run()
    assert auth.login("nguoi_dung", "mat-khau-moi-2") is not None
    # xóa tài khoản phải tick xác nhận
    assert button(at, "Xóa tài khoản").disabled
    at.checkbox(key=f"acc_confirm_{user['user_id']}").check().run()
    button(at, "Xóa tài khoản").click().run()
    assert db.get_user(user["user_id"]) is None


def test_quan_tri_cuoi_cung_khong_tu_xoa_duoc(app_users):
    admin = make_user("quan_tri", role="admin")
    at = run_as(admin, "Tài khoản")
    at.checkbox(key=f"acc_confirm_{admin['user_id']}").check().run()
    button(at, "Xóa tài khoản").click().run()
    assert any("cuối cùng" in e.value for e in at.error) and db.get_user(admin["user_id"]) is not None


def test_tai_khoan_bi_xoa_hoac_ha_quyen_co_hieu_luc_ngay(app_users):
    admin = make_user("quan_tri", role="admin")
    make_user("quan_tri_2", role="admin")          # còn quản trị khác nên hạ quyền được
    at = run_as(admin, "Tài khoản")
    assert "Tài khoản" in tab_labels(at)
    db.set_role(admin["user_id"], "user")                          # bị hạ quyền trong lúc phiên còn mở
    at.run()
    assert "Tài khoản" not in tab_labels(at) and at.radio(key="main_tab").value == "Dự đoán"
    db.delete_user(admin["user_id"])                               # bị xóa tài khoản: tự thành khách
    at.run()
    assert not at.exception and "auth_user_id" not in at.session_state and button(at, "Lưu vào lịch sử dự đoán").disabled


def test_nguoi_dung_them_roi_sua_xoa_nha_cua_minh_va_khong_dong_vao_nha_khac(app_users):
    a, b = make_user("nguoi_a"), make_user("nguoi_b")
    original = db.search_houses({}, "Mới nhập nhất", 1, 1)[0][0]["house_id"]        # dữ liệu gốc, không có người thêm
    theirs = db.add_house(house(note="của B"), created_by=b["user_id"])
    at = run_as(a, "Quản lý nhà")
    at.radio(key="house_mode").set_value("Thêm").run()
    next(n for n in at.number_input if n.label == "Giá bán (AUD)").set_value(777_000)
    button(at, "Thêm nhà").click().run()
    assert not at.exception
    mine = db.search_houses({"created_by": a["user_id"]})[0][0]["house_id"]
    assert db.get_house(mine)["created_by"] == a["user_id"]                        # lưu đúng người thêm
    at.radio(key="house_mode").set_value("Sửa / Xóa").run()
    # nhà của mình: sửa được
    next(n for n in at.number_input if n.label == "Mã nhà cần sửa/xóa").set_value(mine).run()
    next(n for n in at.number_input if n.label == "Giá bán (AUD)").set_value(888_000)
    button(at, "Cập nhật").click().run()
    assert not at.exception and db.get_house(mine)["price"] == 888_000
    # nhà gốc và nhà của người khác: không có form, chỉ có thông báo
    for hid in (original, theirs):
        next(n for n in at.number_input if n.label == "Mã nhà cần sửa/xóa").set_value(hid).run()
        assert any("do chính bạn thêm" in i.value for i in at.info)
        assert not [b_ for b_ in at.button if b_.label in ("Cập nhật", "Xóa nhà")]
    # xóa nhà của mình (phải tick xác nhận)
    next(n for n in at.number_input if n.label == "Mã nhà cần sửa/xóa").set_value(mine).run()
    assert button(at, "Xóa nhà").disabled
    at.checkbox(key=f"confirm_del_{mine}").check().run()
    button(at, "Xóa nhà").click().run()
    assert db.get_house(mine) is None and db.get_house(theirs) is not None and db.get_house(original) is not None


def test_loc_chi_nha_do_toi_them(app_users):
    a = make_user("nguoi_a")
    db.add_house(house(note="nha-rieng-cua-a"), created_by=a["user_id"])
    at = run_as(a, "Quản lý nhà")
    at.checkbox(key="house_mine").check().run()
    assert not at.exception and any("1 nhà khớp bộ lọc" in c.value for c in at.caption)
    assert "house_mine" not in [c.key for c in run("Quản lý nhà").checkbox]       # khách không có ô này


# ---------------------------------------------------------------- lấy dữ liệu trực tuyến
def _csv_df():
    import pandas as pd
    n = 60
    return pd.DataFrame({"Suburb": [f"S{i % 5}" for i in range(n)], "Rooms": [1 + i % 4 for i in range(n)],
                         "Price": [400_000 + 13_000 * i + 90_000 * (i % 4) for i in range(n)]})


@pytest.fixture
def online_tab(monkeypatch):
    """Mô phỏng phiên đăng nhập để kiểm thử quyền tải dữ liệu ngay cả khi thiếu MySQL."""
    monkeypatch.setattr(db, "check", lambda: (True, ""))

    def open_as(role=None):
        user = {"user_id": 1, "username": "nguoi_thu", "role": role, "session_token": "test-session"} if role else None
        monkeypatch.setattr(db, "get_user", lambda uid: user)
        return run_as(user, "Dữ liệu của bạn")

    return open_as


@pytest.mark.parametrize("role", [None, "user"])
def test_khach_khong_lay_duoc_du_lieu_truc_tuyen(online_tab, role):
    at = online_tab(role)
    assert not at.exception and any("Chỉ quản trị viên" in c.value for c in at.caption)
    assert {"custom_url", "custom_ckan_q"}.isdisjoint(t.key for t in at.text_input)


def test_nap_du_lieu_tu_duong_dan_va_bao_loi(online_tab, monkeypatch):
    import online
    import streamlit as st
    st.cache_data.clear()
    calls = []

    def fake(url):
        calls.append(url)
        if "hong" in url:
            raise online.OnlineError("Máy chủ trả về lỗi 404 Not Found.")
        return _csv_df()
    monkeypatch.setattr(online, "load_url", fake)
    at = online_tab("admin")
    at.text_input(key="custom_url").set_value("https://vi-du.org/hong.csv")
    button(at, "Tải dữ liệu").click().run()
    assert not at.exception and any("404" in e.value for e in at.error)
    assert not any("Đã nạp" in s.value for s in at.success)                       # lỗi thì không nạp gì
    at.text_input(key="custom_url").set_value("https://vi-du.org/gia-nha.csv")
    button(at, "Tải dữ liệu").click().run()
    assert not at.exception and any("Đã nạp **gia-nha.csv**: 60 dòng × 3 cột" in s.value for s in at.success)
    assert any("Nguồn trực tuyến: https://vi-du.org/gia-nha.csv" in c.value for c in at.caption)
    assert at.selectbox(key="custom_target").value == "Price"                      # chuyển tiếp được sang bước chọn cột và huấn luyện


def test_dang_xuat_o_tab_khac_xoa_du_lieu_da_nap(online_tab, monkeypatch):
    import online

    monkeypatch.setattr(online, "load_url", lambda _: _csv_df())
    at = online_tab("admin")
    upload_key = at.file_uploader[0].key
    at.text_input(key="custom_url").set_value("https://vi-du.org/data-rieng.csv")
    at.button(key="custom_fetch").click().run()
    assert "custom_df" in at.session_state and "custom_source" in at.session_state

    open_tab(at, "Về mô hình")
    at.button(key="logout").click().run()
    open_tab(at, "Dữ liệu của bạn")
    assert not at.exception and all(key not in at.session_state for key in ("custom_df", "custom_source", "custom_job"))
    assert at.file_uploader[0].key != upload_key and not at.dataframe


def test_dat_lai_mat_khau_thu_hoi_phien_dang_mo(monkeypatch):
    old_password = "mat-khau-cu-123"
    new_password = "mat-khau-moi-456"
    row = {"user_id": 1, "username": "nguoi_thu", "role": "user", "locked": False,
           "password_hash": auth.hash_password(old_password)}

    def current_row(_):
        return dict(row, session_token=hashlib.sha256(row["password_hash"].encode("utf-8")).hexdigest())

    def write_password(_, password_hash):
        row["password_hash"] = password_hash
        return True

    monkeypatch.setattr(db, "check", lambda: (True, ""))
    monkeypatch.setattr(db, "get_user", current_row)
    monkeypatch.setattr(db, "get_user_by_name", lambda _: row)
    monkeypatch.setattr(db, "set_password_hash", write_password)
    monkeypatch.setattr(db, "record_login_success", lambda _: None)
    at = login(run("Về mô hình"), row["username"], old_password)
    assert at.session_state["auth_user_id"] == row["user_id"]
    auth.admin_set_password(row["user_id"], new_password)
    at.run()
    assert not at.exception and "auth_user_id" not in at.session_state and "auth_session_token" not in at.session_state
    login(at, row["username"], new_password)
    assert at.session_state["auth_user_id"] == row["user_id"]


def test_tim_va_nap_tu_cong_du_lieu_mo(online_tab, monkeypatch):
    import online
    import streamlit as st
    st.cache_data.clear()
    pkg = {"title": "House Sales", "organization": "Cơ quan A", "license": "CC-BY 4.0", "notes": "Mô tả",
           "url": "https://data.gov.au/data/dataset/house-sales",
           "resources": [{"id": "r1", "name": "sales", "format": "CSV", "url": "https://x/y.csv", "datastore": False}]}
    monkeypatch.setattr(online, "ckan_search", lambda base, q: [pkg] if q == "house" else [])
    monkeypatch.setattr(online, "ckan_load_resource", lambda base, r: (_csv_df(), "Đã lấy 60/60 dòng."))
    at = online_tab("admin")
    at.text_input(key="custom_ckan_q").set_value("khong-co")
    button(at, "Tìm").click().run()
    assert not at.exception and any("Không có bộ dữ liệu nào" in i.value for i in at.info)
    at.text_input(key="custom_ckan_q").set_value("house")
    button(at, "Tìm").click().run()
    assert not at.exception and at.selectbox(key="custom_ckan_pick").options
    button(at, "Nạp tài nguyên này").click().run()
    assert not at.exception and any("Đã nạp **House Sales**" in s.value for s in at.success)
    cap = " ".join(c.value for c in at.caption)
    assert "giấy phép: CC-BY 4.0" in cap and "data.gov.au/data/dataset/house-sales" in cap and "Đã lấy 60/60 dòng" in cap


def test_public_sidebar_va_tai_url(monkeypatch):
    monkeypatch.delenv("ALLOW_REGISTRATION", raising=False)
    monkeypatch.setattr(db, "check", lambda: (True, ""))
    at = run("Dữ liệu của bạn")
    assert not at.exception and "Đăng ký" not in tab_labels(at)
    assert any("Chỉ quản trị viên" in c.value for c in at.caption)
    assert at.file_uploader[0].label == "Tệp CSV"
    assert not any(t.key == "custom_url" for t in at.text_input)


def test_intro_analysis_without_metadata(monkeypatch):
    import predictor

    monkeypatch.setenv("MYSQL_PORT", "1")
    monkeypatch.setattr(predictor, "load_meta", Mock(side_effect=FileNotFoundError))
    at = AppTest.from_file(APP, default_timeout=300).run()
    assert not at.exception
    at.button(key="intro_analysis").click().run()
    assert not at.exception and at.radio(key="main_tab").value == "Phân tích dữ liệu"
    assert at.metric[0].label == "Số giao dịch"
