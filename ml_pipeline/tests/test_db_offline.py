"""Không cần MySQL: kiểm tra hành vi khi không kết nối được."""
from unittest.mock import MagicMock, Mock

import pytest

import db
import init_db


def test_tim_nha_gioi_han_500_dong_moi_trang(monkeypatch):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []
    monkeypatch.setattr(db, "connect", lambda: conn)
    db.search_houses(page=2, page_size=501, total=1000)
    assert cursor.execute.call_args.args[1][-2:] == [500, 500]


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


def test_reset_khong_dong_vao_du_lieu_khi_thieu_csv(monkeypatch):
    seed, reset = Mock(), Mock()
    monkeypatch.setattr(db, "create_database_if_missing", Mock())
    monkeypatch.setattr(db, "init_schema", Mock())
    monkeypatch.setattr(db, "reset_data", reset)
    monkeypatch.setattr(db, "seed_data", seed)
    monkeypatch.setattr(init_db, "_ensure_admin_from_env", Mock())
    monkeypatch.setattr(init_db.pd, "read_csv", Mock(side_effect=FileNotFoundError))
    monkeypatch.setattr("sys.argv", ["init_db.py", "--reset"])
    with pytest.raises(FileNotFoundError):
        init_db.main()
    seed.assert_not_called()
    reset.assert_not_called()


def test_nap_lai_hoan_tac_khi_insert_house_loi(monkeypatch):
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = {"acquired": 1}
    cursor.executemany.side_effect = [None, db.DBError("lỗi ghi house")]
    open_conn = Mock(return_value=conn)
    monkeypatch.setattr(db.pymysql, "connect", open_conn)
    with pytest.raises(db.DBError):
        db.seed_data([{}], [{}], reset=True)
    assert [call.args[0] for call in cursor.execute.call_args_list[1:]] == [
        "DELETE FROM predictions", "DELETE FROM houses", "DELETE FROM suburbs",
    ]
    open_conn.assert_called_once()
    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
