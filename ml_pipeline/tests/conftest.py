"""Fixture dùng chung. Kiểm thử CSDL chạy trên MySQL thật; nếu không kết nối được thì bỏ qua (CI luôn có MySQL)."""
import os

import pandas as pd
import pytest

import auth
import db
import init_db

SUBURBS = [
    {"suburb": "Richmond", "council_area": "Yarra", "region_name": "Northern Metropolitan", "distance": 2.5,
     "latitude": -37.82, "longitude": 144.99, "property_count": 14949},
    {"suburb": "Hawthorn", "council_area": "Boroondara", "region_name": "Southern Metropolitan", "distance": 5.3,
     "latitude": -37.82, "longitude": 145.03, "property_count": 11308},
]


def house(**over):
    d = {"suburb": "Richmond", "property_type": "h", "rooms": 3, "bathroom": 1, "car": 1, "landsize": 150.0,
         "building_area": 100.0, "year_built": 1950, "sale_date": "2017-05-20", "price": 900_000,
         "address": "1 Test St", "note": None}
    d.update(over)
    return d


@pytest.fixture(autouse=True)
def _bam_nhanh(monkeypatch):
    """Hạ số vòng PBKDF2 khi kiểm thử cho nhanh (giá trị thật nằm ở auth.DEFAULT_ITERATIONS và có kiểm thử riêng)."""
    monkeypatch.setattr(auth, "ITERATIONS", 1000)


def wipe_users():
    with db.connect() as c, c.cursor() as cur:
        cur.execute("DELETE FROM users")


def make_user(name="nguoi_dung", password="mat-khau-tot-1", role="user") -> dict:
    uid = auth.register(name, password, role)
    return {"user_id": uid, "username": name, "password": password, "role": role}


@pytest.fixture(scope="session")
def raw_df():
    df = pd.read_csv(init_db.DATA)
    df["Date"] = pd.to_datetime(df["Date"], format="%d/%m/%Y")
    return df


def _use_database(name):
    """Trỏ cấu hình sang CSDL `name` (tạo nếu cần); bỏ qua kiểm thử nếu không có MySQL."""
    old = os.environ.get("MYSQL_DATABASE")
    os.environ["MYSQL_DATABASE"] = name
    try:
        db.create_database_if_missing()
        db.init_schema()
    except Exception as e:  # noqa: BLE001
        _restore(old)
        if os.environ.get("REQUIRE_MYSQL_TESTS") == "1":
            raise
        pytest.skip(f"Không có MySQL để kiểm thử ({e})")
    return old


def _restore(old):
    if old is None:
        os.environ.pop("MYSQL_DATABASE", None)
    else:
        os.environ["MYSQL_DATABASE"] = old


def _drop(name):
    with db.connect(use_database=False) as c, c.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS `{name}`")


@pytest.fixture(scope="session")
def unit_db():
    """CSDL riêng cho kiểm thử đơn vị (bị xóa khi kết thúc)."""
    name = os.environ.get("MYSQL_TEST_DATABASE", "nha_dat_test")
    old = _use_database(name)
    yield name
    _drop(name)
    _restore(old)


@pytest.fixture
def clean_db(unit_db):
    """Mỗi kiểm thử bắt đầu với 2 suburb và không có nhà."""
    db.reset_data()
    wipe_users()
    db.bulk_insert_suburbs(SUBURBS)
    return unit_db


@pytest.fixture(scope="session")
def app_db(raw_df):
    """CSDL đã nạp toàn bộ dữ liệu thật, dùng cho kiểm thử giao diện."""
    name = os.environ.get("MYSQL_TEST_DATABASE", "nha_dat_test") + "_app"
    old = _use_database(name)
    db.reset_data()
    wipe_users()
    suburbs, houses = init_db.build_rows(raw_df)
    db.bulk_insert_suburbs(suburbs)
    db.bulk_insert_houses(houses)
    yield name
    _drop(name)
    _restore(old)


@pytest.fixture
def app_users(app_db):
    """Không có tài khoản nào khi bắt đầu mỗi kiểm thử giao diện (dùng CSDL đầy đủ dữ liệu)."""
    wipe_users()
    return app_db
