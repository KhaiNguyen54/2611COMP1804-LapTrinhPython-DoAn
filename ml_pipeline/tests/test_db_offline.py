"""Không cần MySQL: kiểm tra hành vi khi không kết nối được."""
import db


def test_check_bao_loi_ro_rang_khi_khong_ket_noi(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "1")  # cổng đóng
    ok, msg = db.check()
    assert ok is False and "MySQL" in msg


def test_ten_csdl_khong_an_toan_bi_tu_choi(monkeypatch):
    monkeypatch.setenv("MYSQL_DATABASE", "x`; DROP DATABASE mysql; --")
    try:
        db.create_database_if_missing()
        assert False, "phải từ chối tên CSDL không an toàn"
    except ValueError:
        pass
