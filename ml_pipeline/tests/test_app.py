"""Kiểm thử luồng giao diện Streamlit (AppTest): có MySQL và khi chưa có MySQL."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

import db
from conftest import house

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")


def run():
    return AppTest.from_file(APP, default_timeout=300).run()


def button(at, label):
    return next(b for b in at.button if b.label == label)


def test_chay_duoc_khi_chua_co_mysql(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    assert not at.exception
    assert "AUD" in at.metric[0].value                         # vẫn dự đoán được
    assert button(at, "Lưu vào lịch sử dự đoán").disabled     # nhưng không lưu được
    assert any("MySQL" in w.value for w in at.warning)         # và có hướng dẫn rõ ràng


def test_doi_dau_vao_thay_doi_ket_qua(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    p1 = at.metric[0].value
    at.selectbox[0].set_value("Hawthorn").run()
    assert not at.exception and at.metric[0].value != p1
    at.checkbox[1].uncheck().run()                              # bỏ diện tích xây dựng
    assert not at.exception and "AUD" in at.metric[0].value


def test_luong_du_doan_luu_lich_su(app_db):
    with db.connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM predictions")
    at = run()
    assert not at.exception and not button(at, "Lưu vào lịch sử dự đoán").disabled
    button(at, "Lưu vào lịch sử dự đoán").click().run()
    assert not at.exception and any("Đã lưu lượt dự đoán" in s.value for s in at.success)
    rows, total = db.list_predictions()
    assert total == 1 and rows[0]["suburb"] == "Richmond" and rows[0]["price_low"] < rows[0]["predicted_price"] < rows[0]["price_high"]


def test_luong_them_sua_xoa_nha(app_db):
    n0 = db.house_stats()["n"]
    at = run()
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


def test_loc_va_phan_trang_tren_giao_dien(app_db):
    at = run()
    at.multiselect[0].set_value(["Hawthorn"]).run()
    expected = db.search_houses({"suburbs": ["Hawthorn"]})[1]
    assert not at.exception and any(f"{expected:,} nhà khớp bộ lọc" in c.value for c in at.caption)
    at.multiselect[0].set_value([]).run()
    at.text_input[0].set_value("khong-co-dia-chi-nay-xyz").run()
    assert any("Không có nhà nào khớp" in i.value for i in at.info)


def test_tab_phan_tich_hien_nhan_xet_va_bieu_do(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    assert any("Loại nhà" in m.value for m in at.markdown)


# ---------------------------------------------------------------- tab "Dữ liệu của bạn"
def test_luong_du_lieu_cua_ban_huan_luyen_va_du_doan(monkeypatch, tmp_path):
    import automl
    monkeypatch.setenv("MYSQL_PORT", "1")
    monkeypatch.setattr(automl, "MODEL_DIR", tmp_path)
    at = run()
    button(at, "Dùng dữ liệu mẫu").click().run()
    assert not at.exception and any("Đã nạp" in s.value for s in at.success)
    assert at.selectbox(key="custom_target").value == "Price"       # tự gợi ý đúng cột giá
    assert at.selectbox(key="custom_time").value == "Date"          # và cột ngày
    button(at, "Huấn luyện mô hình").click().run()
    assert not at.exception
    assert any("Mô hình tốt nhất" == m.label for m in at.metric)
    assert any("MAE" in m.label for m in at.metric)
    # dự đoán một dòng
    assert any("Giá dự đoán (Price)" == m.label for m in at.metric)
    # lưu rồi liệt kê
    at.text_input(key="custom_savename").set_value("thu nghiem").run()
    button(at, "Lưu mô hình").click().run()
    assert not at.exception and any("Đã lưu mô hình" in s.value for s in at.success)
    assert [s["name"] for s in automl.list_saved()] == ["thu_nghiem"]


def test_du_lieu_cua_ban_chon_cot_khong_phai_so_bao_loi_de_hieu(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")
    at = run()
    button(at, "Dùng dữ liệu mẫu").click().run()
    at.multiselect(key="custom_drop").set_value(["Rooms", "Distance", "Bathroom", "Car", "Landsize", "BuildingArea", "YearBuilt",
                                                 "Lattitude", "Longtitude", "Propertycount", "Postcode", "Bedroom2", "Type",
                                                 "Suburb", "Method", "SellerG", "Regionname", "CouncilArea", "Address", "Date"]).run()
    button(at, "Huấn luyện mô hình").click().run()
    assert not at.exception and at.error and any("đặc trưng" in e.value for e in at.error)
