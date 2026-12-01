"""Kiểm thử lớp CSDL trên MySQL thật: ràng buộc, thêm/xem/sửa/xóa, lọc, phân trang, chống chèn SQL, nạp dữ liệu."""
import datetime as dt

import pytest

import db
import init_db
from conftest import house


def test_schema_chay_lap_lai_khong_loi(unit_db):
    db.init_schema()
    db.init_schema()
    assert db.check() == (True, "")


# ------------------------------------------------------------ thêm / xem / sửa / xóa
def test_them_xem_sua_xoa(clean_db):
    hid = db.add_house(house())
    got = db.get_house(hid)
    assert got["suburb"] == "Richmond" and got["price"] == 900_000 and got["sale_date"] == dt.date(2017, 5, 20)
    assert db.admin_update_house(hid, house(price=950_000, note="đã sửa")) is True
    assert db.get_house(hid)["price"] == 950_000 and db.get_house(hid)["note"] == "đã sửa"
    assert db.admin_delete_house(hid) is True
    assert db.get_house(hid) is None and db.admin_delete_house(hid) is False


def test_sua_khong_doi_gia_tri_van_tinh_la_thanh_cong(clean_db):
    """Lỗi từng gặp: MySQL báo 0 dòng khi giá trị không đổi nên giao diện báo nhầm 'không có bản ghi'."""
    hid = db.add_house(house())
    assert db.admin_update_house(hid, house()) is True
    assert db.admin_update_house(999_999, house()) is False


def test_truong_tuy_chon_luu_null(clean_db):
    hid = db.add_house(house(bathroom=None, car=None, landsize=None, building_area=None, year_built=None, address=""))
    r = db.get_house(hid)
    assert all(r[k] is None for k in ("bathroom", "car", "landsize", "building_area", "year_built", "address"))


def test_du_lieu_sai_bi_chan_truoc_khi_ghi(clean_db):
    for bad in ({"price": 0}, {"rooms": 0}, {"property_type": "x"}, {"sale_date": "abc"}, {"suburb": ""}):
        with pytest.raises(ValueError):
            db.add_house(house(**bad))
    assert db.house_stats()["n"] == 0


# ------------------------------------------------------------ ràng buộc ở mức CSDL (bỏ qua lớp kiểm tra Python)
def _raw_insert(**over):
    d = house(**over)
    with db.connect() as c, c.cursor() as cur:
        cur.execute("INSERT INTO houses (suburb, property_type, rooms, sale_date, price) VALUES (%s,%s,%s,%s,%s)",
                    (d["suburb"], d["property_type"], d["rooms"], d["sale_date"], d["price"]))


def test_khoa_ngoai_suburb(clean_db):
    with pytest.raises(db.DBError):
        _raw_insert(suburb="Không tồn tại")
    with pytest.raises(db.DBError):
        db.add_house(house(suburb="Không tồn tại"))


@pytest.mark.parametrize("bad", [{"property_type": "x"}, {"price": 0}, {"rooms": 0}, {"rooms": 21}])
def test_check_constraint(clean_db, bad):
    with pytest.raises(db.DBError):
        _raw_insert(**bad)


def test_khong_xoa_duoc_suburb_dang_duoc_dung(clean_db):
    db.add_house(house())
    with pytest.raises(db.DBError):
        with db.connect() as c, c.cursor() as cur:
            cur.execute("DELETE FROM suburbs WHERE suburb = 'Richmond'")


# ------------------------------------------------------------ tìm kiếm, lọc, sắp xếp, phân trang
@pytest.fixture
def sample(clean_db):
    rows = [house(price=500_000, property_type="u", rooms=1, sale_date="2016-03-01", address="10 Alpha Rd"),
            house(price=800_000, property_type="t", rooms=2, sale_date="2016-09-15", address="20 Beta St"),
            house(suburb="Hawthorn", price=1_200_000, property_type="h", rooms=4, sale_date="2017-02-10", address="30 Gamma Ave"),
            house(suburb="Hawthorn", price=2_000_000, property_type="h", rooms=5, sale_date="2017-08-30", address="40 Delta Pl",
                  note="giảm 50% và 100_000 phí")]
    return [db.add_house(r) for r in rows]


def test_loc_theo_tung_dieu_kien(sample):
    q = lambda **f: db.search_houses(f)[1]
    assert q() == 4
    assert q(suburbs=["Hawthorn"]) == 2
    assert q(types=["h"]) == 2 and q(types=["u", "t"]) == 2
    assert q(price_min=800_000) == 3 and q(price_max=800_000) == 2 and q(price_min=600_000, price_max=1_500_000) == 2
    assert q(rooms_min=2, rooms_max=4) == 2
    assert q(date_from=dt.date(2017, 1, 1)) == 2 and q(date_to=dt.date(2016, 12, 31)) == 2
    assert q(keyword="beta") == 1 and q(keyword="hawthorn") == 2
    assert q(suburbs=["Hawthorn"], types=["h"], price_max=1_500_000) == 1  # kết hợp nhiều điều kiện


def test_sap_xep_va_phan_trang(sample):
    asc, _ = db.search_houses({}, "Giá tăng dần")
    assert [r["price"] for r in asc] == sorted(r["price"] for r in asc)
    desc, _ = db.search_houses({}, "Giá giảm dần")
    assert desc[0]["price"] == 2_000_000
    p1, total = db.search_houses({}, "Giá tăng dần", page=1, page_size=3)
    p2, _ = db.search_houses({}, "Giá tăng dần", page=2, page_size=3)
    assert total == 4 and len(p1) == 3 and len(p2) == 1
    assert {r["house_id"] for r in p1}.isdisjoint({r["house_id"] for r in p2})
    assert db.search_houses({}, "kiểu sắp xếp lạ")[1] == 4  # không lọt tên cột tùy ý vào SQL


def test_chong_chen_sql_va_ky_tu_dai_dien(sample):
    rows, total = db.search_houses({"keyword": "'; DROP TABLE houses; --"})
    assert total == 0 and db.house_stats()["n"] == 4  # bảng còn nguyên
    assert db.search_houses({"suburbs": ["x' OR '1'='1"]})[1] == 0
    assert db.search_houses({"keyword": "%"})[1] == 1   # chỉ khớp dấu % có thật trong ghi chú
    assert db.search_houses({"keyword": "_"})[1] == 1


# ------------------------------------------------------------ lịch sử dự đoán
def _pred(**over):
    d = {"house_id": None, "suburb": "Richmond", "property_type": "h", "rooms": 3, "bathroom": 1, "car": 1, "distance": 2.5,
         "landsize": 150, "building_area": None, "year_built": None, "sale_month": 6, "sale_year": 2017,
         "predicted_price": 1_000_000.4, "price_low": 800_000, "price_high": 1_250_000, "model_version": "test"}
    d.update(over)
    return d


def test_lich_su_du_doan_them_xem_sua_xoa(clean_db):
    pid = db.add_prediction(_pred())
    rows, total = db.admin_list_predictions()
    assert total == 1 and rows[0]["predicted_price"] == 1_000_000 and rows[0]["actual_price"] is None
    assert db.admin_set_actual_price(pid, 1_100_000) is True and db.admin_list_predictions()[0][0]["actual_price"] == 1_100_000
    assert db.admin_set_actual_price(pid, None) is True and db.admin_list_predictions()[0][0]["actual_price"] is None
    with pytest.raises(ValueError):
        db.admin_set_actual_price(pid, 0)
    assert db.admin_list_predictions("Hawthorn")[1] == 0 and db.admin_list_predictions("Richmond")[1] == 1
    assert db.admin_delete_prediction(pid) is True and db.admin_list_predictions()[1] == 0


def test_khoang_du_doan_sai_thu_tu_bi_chan(clean_db):
    with pytest.raises(db.DBError):
        db.add_prediction(_pred(price_low=2_000_000))  # cận dưới > giá dự đoán


def test_xoa_nha_giu_lai_lich_su_va_bo_lien_ket(clean_db):
    hid = db.add_house(house())
    db.add_prediction(_pred(house_id=hid))
    db.admin_delete_house(hid)
    rows, total = db.admin_list_predictions()
    assert total == 1 and rows[0]["house_id"] is None


# ------------------------------------------------------------ nạp dữ liệu từ CSV
def test_nap_du_lieu_tu_csv_va_lam_sach(unit_db, raw_df):
    sample = raw_df.head(400)
    suburbs, houses = init_db.build_rows(sample)
    assert db.seed_data(suburbs, houses, reset=True)
    assert not db.seed_data(suburbs, houses)
    with pytest.raises(db.DBError):
        db.seed_data(suburbs, [dict(houses[0], suburb="_suburb_khong_co_")], reset=True)
    assert db.house_stats()["n"] == 400 and len(db.list_suburbs()) == sample["Suburb"].nunique()
    with db.connect() as c, c.cursor() as cur:
        cur.execute("SELECT COUNT(*) n FROM houses WHERE landsize = 0 OR building_area = 0 OR year_built < 1800 OR bathroom = 0")
        assert cur.fetchone()["n"] == 0  # giá trị vô lý đã thành NULL, không vào CSDL
    db.bulk_insert_suburbs(suburbs)  # nạp lại suburb không lỗi (upsert)
    assert len(db.list_suburbs()) == sample["Suburb"].nunique()
