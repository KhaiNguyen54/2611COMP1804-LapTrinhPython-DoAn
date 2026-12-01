import datetime as dt
import math

from validation import checked_house, normalize_house, validate_house
from conftest import house


def test_hop_le():
    assert validate_house(house()) == []


def test_chuan_hoa_nan_va_chuoi_rong_thanh_none():
    d = normalize_house(house(bathroom=math.nan, car="", landsize="  ", sale_date="2017-05-20", rooms="3"))
    assert d["bathroom"] is None and d["car"] is None and d["landsize"] is None
    assert d["rooms"] == 3 and d["sale_date"] == dt.date(2017, 5, 20)


def test_thieu_truong_bat_buoc():
    errs = validate_house(house(suburb="", price=None, rooms=None))
    assert len(errs) == 3


def test_ngoai_khoang():
    for bad in ({"rooms": 0}, {"rooms": 21}, {"price": 0}, {"price": -5}, {"bathroom": 11}, {"car": -1},
                {"year_built": 1700}, {"year_built": 2031}, {"landsize": 0}, {"landsize": 200_000},
                {"building_area": 20_000}, {"property_type": "x"}, {"sale_date": "không phải ngày"}):
        assert validate_house(house(**bad)), bad


def test_sai_kieu_khong_gay_ngoai_le():
    assert validate_house(house(rooms="abc", price="xyz", landsize="lớn"))
    errors = validate_house(house(suburb=123, rooms=float("inf"), car=2.5, address=False, property_type=[]))
    assert len(errors) == 5
    assert validate_house(house(rooms=True))
    assert checked_house(house(rooms="3.0", landsize="125.75"))["landsize"] == 125.75


def test_trường_tuy_chon_cho_phep_none():
    assert validate_house(house(bathroom=None, car=None, landsize=None, building_area=None, year_built=None, address=None)) == []


def test_chuoi_qua_dai():
    assert validate_house(house(address="x" * 121))
    assert validate_house(house(note="x" * 256))
    assert validate_house(house(suburb="x" * 60)) == []
    assert validate_house(house(suburb="x" * 61))


def test_nam_xay_va_ngay_ban_phai_nhat_quan():
    assert validate_house(None)
    for date in ("0001-01-01", "2099-01-01"):
        assert any("giai đoạn" in error for error in validate_house(house(sale_date=date)))
    assert any("Năm xây" in error for error in validate_house(house(year_built=2025, sale_date="2017-01-01")))


def test_canh_bao_mem_cho_du_lieu_nha_bat_thuong():
    from validation import house_warnings

    unusual = house(rooms=1, bathroom=2, landsize=100, building_area=150)
    assert validate_house(unusual) == []
    assert len(house_warnings(unusual)) == 2
    assert len(house_warnings(dict(unusual, property_type="u"))) == 1
    assert house_warnings(house()) == []
