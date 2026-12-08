"""Kiểm thử tài khoản: băm mật khẩu, đăng ký, đăng nhập, khóa tạm, phân quyền, dữ liệu theo từng người dùng, nâng cấp CSDL cũ."""
import pytest

import auth
import db
import init_db
import manage_users
from conftest import house, make_user, wipe_users


# ---------------------------------------------------------------- băm mật khẩu (không cần MySQL)
def test_bam_mat_khau_co_muoi_rieng_va_khong_luu_ban_ro():
    a, b = auth.hash_password("mat-khau-tot-1"), auth.hash_password("mat-khau-tot-1")
    assert a != b                                              # muối khác nhau
    assert "mat-khau-tot-1" not in a and a.startswith("pbkdf2_sha256$")
    assert auth.verify_password("mat-khau-tot-1", a) and auth.verify_password("mat-khau-tot-1", b)
    assert not auth.verify_password("mat-khau-tot-2", a)


def test_xac_minh_chuoi_bam_hong_khong_gay_sap():
    for bad in ("", "abc", "pbkdf2_sha256$x$y$z", "md5$1$00$00", None, "pbkdf2_sha256$1000$zz$zz"):
        assert auth.verify_password("x", bad) is False
    algo, _, salt, digest = auth.hash_password("mat-khau-tot-1").split("$")
    for rounds in ("-1", "2000001", "9" * 25):
        assert auth.verify_password("mat-khau-tot-1", f"{algo}${rounds}${salt}${digest}") is False


def test_so_vong_bam_that_du_manh():
    """Kiểm thử đã hạ ITERATIONS cho nhanh; giá trị mặc định dùng thật phải đạt khuyến nghị OWASP."""
    assert auth.DEFAULT_ITERATIONS >= 600_000
    assert auth.hash_password("mat-khau-tot-1").split("$")[1] == "1000"            # đang dùng ITERATIONS đã hạ
    assert auth.hash_password("mat-khau-tot-1", auth.DEFAULT_ITERATIONS).split("$")[1] == str(auth.DEFAULT_ITERATIONS)


@pytest.mark.parametrize("name", ["ab", "a" * 31, "co dau cach", "tiếng_việt", "x';--", "ten@mail", "", "   ", None])
def test_ten_dang_nhap_khong_hop_le(name):
    with pytest.raises(ValueError):
        auth.validate_username(name)


def test_ten_dang_nhap_duoc_chuan_hoa_chu_thuong():
    assert auth.validate_username("  Nguoi.Dung-01 ") == "nguoi.dung-01"


def test_mat_khau_dung_go_thoi_gian_cho(monkeypatch):
    password = "mat-khau-tot-1"
    row = {"user_id": 7, "username": "nguoi_dung", "role": "user",
           "password_hash": auth.hash_password(password), "locked": True}
    cleared = []
    monkeypatch.setattr(db, "get_user_by_name", lambda _: row)
    monkeypatch.setattr(db, "record_login_success", cleared.append)
    assert auth.login("nguoi_dung", "sai-mat-khau") is None
    assert cleared == []
    assert auth.login("nguoi_dung", password)["user_id"] == 7
    assert cleared == [7]


@pytest.mark.parametrize("pw", ["ngan", "1234567", "x" * 129, "password", "12345678", "ADMIN123", "password123"])
def test_mat_khau_yeu_bi_tu_choi(pw):
    with pytest.raises(ValueError):
        auth.validate_password(pw, "ten")


def test_mat_khau_khong_duoc_trung_ten_dang_nhap():
    with pytest.raises(ValueError):
        auth.validate_password("Khainguyen", "khainguyen")
    auth.validate_password("mat-khau-tot-1", "khainguyen")


def test_bang_phan_quyen():
    guest, user, admin = None, {"role": "user"}, {"role": "admin"}
    for act in ("save_prediction", "save_model", "add_house", "edit_own_house", "delete_own_house"):
        assert not auth.can(guest, act) and auth.can(user, act) and auth.can(admin, act)
    for act in ("edit_house", "delete_house", "view_all_predictions", "manage_users", "fetch_online"):
        assert not auth.can(guest, act) and not auth.can(user, act) and auth.can(admin, act)
    assert not auth.can(admin, "hanh_dong_la") and not auth.can({"role": "root"}, "add_house") and not auth.can({}, "add_house")


def test_cho_phep_dang_ky_theo_bien_moi_truong(monkeypatch):
    monkeypatch.delenv("ALLOW_REGISTRATION", raising=False)
    assert not auth.registration_open()
    for v in ("0", "false", "No", "off"):
        monkeypatch.setenv("ALLOW_REGISTRATION", v)
        assert not auth.registration_open()
    monkeypatch.setenv("ALLOW_REGISTRATION", "1")
    assert auth.registration_open()


# ---------------------------------------------------------------- đăng ký / đăng nhập (MySQL thật)
def test_dang_ky_luu_ban_bam_va_ten_chu_thuong(clean_db):
    uid = auth.register("Nguoi_Dung", "mat-khau-tot-1")
    row = db.get_user_by_name("nguoi_dung")
    assert row["user_id"] == uid and row["role"] == "user" and "mat-khau-tot-1" not in row["password_hash"]
    assert "password_hash" not in db.get_user(uid)             # hàm công khai không trả băm


def test_dang_ky_trung_ten_khong_phan_biet_hoa_thuong(clean_db):
    auth.register("nguoi_dung", "mat-khau-tot-1")
    with pytest.raises(ValueError, match="đã được dùng"):
        auth.register("NGUOI_DUNG", "mat-khau-tot-2")
    assert len(db.list_users()) == 1


def test_dang_ky_du_lieu_sai_khong_tao_tai_khoan(clean_db):
    for u, p in (("a", "mat-khau-tot-1"), ("nguoi_dung", "ngan")):
        with pytest.raises(ValueError):
            auth.register(u, p)
    with pytest.raises(ValueError):
        auth.register("nguoi_dung", "mat-khau-tot-1", role="root")
    assert len(db.list_users()) == 0


def test_rang_buoc_csdl_chan_vai_tro_va_ten_sai_khi_bo_qua_python(clean_db):
    """Lớp phòng thủ thứ hai: dù mã bỏ sót kiểm tra, MySQL vẫn từ chối."""
    for name, role in (("nguoi_dung", "root"), ("ab", "user")):
        with pytest.raises(db.DBError):
            with db.connect() as c, c.cursor() as cur:
                cur.execute("INSERT INTO users (username, password_hash, role) VALUES (%s, 'x', %s)", (name, role))


def test_dang_nhap_dung_va_sai(clean_db):
    u = make_user()
    got = auth.login("  NGUOI_DUNG ", u["password"])           # không phân biệt hoa thường, bỏ khoảng trắng đầu/cuối
    assert got == {"user_id": u["user_id"], "username": "nguoi_dung", "role": "user"}
    assert db.get_user(u["user_id"])["last_login"] is not None
    assert auth.login("nguoi_dung", "sai-mat-khau") is None
    assert auth.login("khong_ton_tai", u["password"]) is None   # cùng kết quả với sai mật khẩu, không lộ tài khoản nào có thật


def test_dang_nhap_chong_chen_sql_va_dau_vao_la(clean_db):
    u = make_user()
    for name, pw in (("' OR '1'='1", "' OR '1'='1"), ("nguoi_dung' --", "x"), (u["username"], "' OR 1=1 --"),
                     ("", ""), (None, None), (u["username"], "x" * 5000)):
        assert auth.login(name, pw) is None
    assert len(db.list_users()) == 1
    assert auth.login(u["username"], u["password"]) is not None  # tài khoản thật vẫn bình thường, bộ đếm không bị hỏng


def test_khoa_tam_sau_nhieu_lan_sai(clean_db):
    u = make_user()
    for _ in range(5):
        assert auth.login(u["username"], "sai-mat-khau") is None
    assert db.get_user_by_name(u["username"])["locked"]
    assert auth.login(u["username"], "sai-mat-khau") is None
    assert auth.login(u["username"], u["password"]) is not None
    assert [x["locked"] for x in db.list_users()] == [0]


def test_het_han_khoa_thi_dang_nhap_lai_duoc(clean_db):
    u = make_user()
    for _ in range(auth.MAX_ATTEMPTS):
        auth.login(u["username"], "sai-mat-khau")
    with db.connect() as c, c.cursor() as cur:                   # tua thời gian: coi như đã quá hạn khóa
        cur.execute("UPDATE users SET locked_until = NOW() - INTERVAL 1 MINUTE WHERE user_id = %s", (u["user_id"],))
    assert auth.login(u["username"], u["password"]) is not None
    row = db.get_user_by_name(u["username"])
    assert not row["locked"] and row["failed_logins"] == 0 and row["locked_until"] is None


def test_sai_it_lan_chua_bi_khoa_va_dang_nhap_dung_xoa_bo_dem(clean_db):
    u = make_user()
    for _ in range(auth.MAX_ATTEMPTS - 1):
        auth.login(u["username"], "sai-mat-khau")
    assert db.get_user_by_name(u["username"])["failed_logins"] == auth.MAX_ATTEMPTS - 1
    assert not db.get_user_by_name(u["username"])["locked"]
    assert auth.login(u["username"], u["password"]) is not None
    assert db.get_user_by_name(u["username"])["failed_logins"] == 0
    auth.login(u["username"], "sai-mat-khau")                    # đếm lại từ đầu, chưa khóa
    assert not db.get_user_by_name(u["username"])["locked"]


def test_khoa_mot_tai_khoan_khong_anh_huong_tai_khoan_khac(clean_db):
    a, b = make_user("nguoi_a"), make_user("nguoi_b")
    for _ in range(auth.MAX_ATTEMPTS):
        auth.login(a["username"], "sai-mat-khau")
    assert auth.login(a["username"], "sai-mat-khau") is None
    assert auth.login(b["username"], b["password"]) is not None


def test_doi_mat_khau(clean_db):
    u = make_user()
    with pytest.raises(ValueError, match="hiện tại"):
        auth.change_password(u["user_id"], "sai-mat-khau", "mat-khau-moi-2")
    with pytest.raises(ValueError):                              # mật khẩu mới quá yếu
        auth.change_password(u["user_id"], u["password"], "ngan")
    assert auth.login(u["username"], u["password"]) is not None  # chưa đổi gì
    auth.change_password(u["user_id"], u["password"], "mat-khau-moi-2")
    assert auth.login(u["username"], u["password"]) is None
    assert auth.login(u["username"], "mat-khau-moi-2") is not None


def test_quan_tri_dat_lai_mat_khau_va_mo_khoa(clean_db):
    u = make_user()
    before = auth.login(u["username"], u["password"], with_session=True)["session_token"]
    assert db.get_user(u["user_id"])["session_token"] == before
    for _ in range(auth.MAX_ATTEMPTS):
        auth.login(u["username"], "sai-mat-khau")
    auth.admin_set_password(u["user_id"], "mat-khau-moi-2")
    after = auth.login(u["username"], "mat-khau-moi-2", with_session=True)["session_token"]
    assert after != before and db.get_user(u["user_id"])["session_token"] == after
    with pytest.raises(ValueError):
        auth.admin_set_password(999_999, "mat-khau-moi-2")


# ---------------------------------------------------------------- quản trị viên cuối cùng, tạo quản trị đầu tiên
def test_khong_xoa_hay_ha_quyen_quan_tri_vien_cuoi_cung(clean_db):
    admin, user = make_user("quan_tri", role="admin"), make_user("nguoi_dung")
    with pytest.raises(ValueError, match="cuối cùng"):
        db.delete_user(admin["user_id"])
    with pytest.raises(ValueError, match="cuối cùng"):
        db.set_role(admin["user_id"], "user")
    assert db.get_user(admin["user_id"])["role"] == "admin"
    db.set_role(user["user_id"], "admin")                        # có hai quản trị thì được
    assert db.set_role(admin["user_id"], "user") is True
    with pytest.raises(ValueError, match="cuối cùng"):
        db.delete_user(user["user_id"])
    assert db.delete_user(admin["user_id"]) is True              # đã hạ xuống người dùng thường nên xóa được
    assert db.delete_user(999_999) is False
    with pytest.raises(ValueError):
        db.set_role(user["user_id"], "root")


def test_ensure_admin_tao_mot_lan_va_khong_doi_mat_khau_cu(clean_db):
    assert auth.ensure_admin("Quan_Tri", "mat-khau-tot-1") == "created"
    assert auth.ensure_admin("quan_tri", "mat-khau-khac-2") == "exists"
    assert auth.login("quan_tri", "mat-khau-tot-1")["role"] == "admin"
    assert auth.login("quan_tri", "mat-khau-khac-2") is None
    with pytest.raises(ValueError):
        auth.ensure_admin("quan_tri2", "ngan")


def test_init_db_tao_quan_tri_tu_bien_moi_truong(clean_db, monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", "quan_tri")
    monkeypatch.setenv("ADMIN_PASSWORD", "mat-khau-tot-1")
    init_db._ensure_admin_from_env()
    init_db._ensure_admin_from_env()                             # chạy lại an toàn
    assert [u["username"] for u in db.list_users()] == ["quan_tri"]
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    with pytest.raises(SystemExit):                              # chỉ có tên mà thiếu mật khẩu: báo lỗi, không bỏ qua im lặng
        init_db._ensure_admin_from_env()
    monkeypatch.setenv("ADMIN_PASSWORD", "ngan")
    with pytest.raises(SystemExit):
        init_db._ensure_admin_from_env()
    monkeypatch.delenv("ADMIN_USERNAME")
    monkeypatch.delenv("ADMIN_PASSWORD")
    init_db._ensure_admin_from_env()                             # không đặt gì: bỏ qua


def test_reset_du_lieu_khong_xoa_tai_khoan(clean_db):
    make_user()
    db.reset_data()
    assert len(db.list_users()) == 1


# ---------------------------------------------------------------- lịch sử dự đoán theo người dùng
PRED = {"suburb": "Richmond", "property_type": "h", "rooms": 3, "bathroom": 1, "car": 1, "distance": 2.5, "landsize": 150,
        "building_area": 100, "year_built": 1950, "sale_month": 5, "sale_year": 2017, "predicted_price": 900_000,
        "price_low": 800_000, "price_high": 1_000_000, "model_version": "t"}


def test_lich_su_duoc_tach_theo_nguoi_dung(clean_db):
    a, b = make_user("nguoi_a"), make_user("nguoi_b")
    pa = db.add_prediction(dict(PRED, user_id=a["user_id"]))
    pb = db.add_prediction(dict(PRED, user_id=b["user_id"]))
    assert [r["prediction_id"] for r in db.list_predictions(user_id=a["user_id"])[0]] == [pa]
    rows, total = db.admin_list_predictions()
    assert total == 2 and {r["username"] for r in rows} == {"nguoi_a", "nguoi_b"}
    # người này không sửa/xóa được lượt của người kia, kể cả khi biết mã
    assert db.delete_prediction(pb, owner_id=a["user_id"]) is False
    assert db.set_actual_price(pb, 5, owner_id=a["user_id"]) is False
    assert db.set_actual_price(pb, 1_000_000, owner_id=b["user_id"]) is True
    assert db.delete_prediction(pa, owner_id=a["user_id"]) is True
    assert db.admin_delete_prediction(pb) is True                      # owner_id=None (quản trị) xóa được mọi lượt


def test_xoa_tai_khoan_giu_lai_lich_su_khong_gan_nguoi_dung(clean_db):
    a, _ = make_user("nguoi_a"), make_user("quan_tri", role="admin")
    pid = db.add_prediction(dict(PRED, user_id=a["user_id"]))
    assert db.delete_user(a["user_id"]) is True
    rows, total = db.admin_list_predictions()
    assert total == 1 and rows[0]["prediction_id"] == pid and rows[0]["user_id"] is None and rows[0]["username"] is None


# ---------------------------------------------------------------- nhà theo người thêm
def test_chu_nha_sua_xoa_duoc_nha_cua_minh_nhung_khong_dong_vao_nha_nguoi_khac(clean_db):
    a, b = make_user("nguoi_a"), make_user("nguoi_b")
    mine, theirs, original = (db.add_house(house(), created_by=a["user_id"]), db.add_house(house(), created_by=b["user_id"]),
                              db.add_house(house()))                       # nhà gốc: không có người thêm
    assert db.get_house(mine)["created_by"] == a["user_id"] and db.get_house(original)["created_by"] is None
    assert db.update_house(mine, house(price=950_000), owner_id=a["user_id"]) is True
    assert db.get_house(mine)["price"] == 950_000 and db.get_house(mine)["created_by"] == a["user_id"]   # sửa không đổi người thêm
    for hid in (theirs, original):                                         # kể cả khi biết mã
        assert db.update_house(hid, house(price=1), owner_id=a["user_id"]) is False
        assert db.delete_house(hid, owner_id=a["user_id"]) is False
        assert db.get_house(hid)["price"] == 900_000
    assert db.delete_house(mine, owner_id=a["user_id"]) is True
    assert db.admin_update_house(original, house(price=910_000)) is True        # owner_id=None (quản trị) sửa được mọi nhà
    assert db.admin_delete_house(theirs) is True


def test_loc_nha_cua_toi_va_cot_nguoi_them(clean_db):
    a = make_user("nguoi_a")
    db.add_house(house(), created_by=a["user_id"])
    db.add_house(house())
    rows, total = db.search_houses({"created_by": a["user_id"]})
    assert total == 1 and rows[0]["creator"] == "nguoi_a"
    assert db.search_houses({})[1] == 2


def test_xoa_tai_khoan_giu_lai_nha_va_thanh_du_lieu_chung(clean_db):
    a, _ = make_user("nguoi_a"), make_user("quan_tri", role="admin")
    hid = db.add_house(house(), created_by=a["user_id"])
    db.delete_user(a["user_id"])
    assert db.get_house(hid)["created_by"] is None


# ---------------------------------------------------------------- nâng cấp CSDL tạo từ phiên bản cũ
def test_nang_cap_csdl_cu_chua_co_cot_user_id(clean_db):
    with db.connect() as c, c.cursor() as cur:                   # mô phỏng CSDL của phiên bản trước khi có tài khoản
        cur.execute("ALTER TABLE predictions DROP FOREIGN KEY fk_pred_user")
        cur.execute("ALTER TABLE predictions DROP COLUMN user_id")
        cur.execute("ALTER TABLE houses DROP FOREIGN KEY fk_houses_creator")
        cur.execute("ALTER TABLE houses DROP COLUMN created_by")
    ok, msg = db.check()
    assert not ok and "init_db.py" in msg                        # app báo rõ cần chạy init_db
    db.init_schema()
    db.init_schema()                           # nâng cấp, chạy lặp lại không lỗi
    assert db.check() == (True, "")
    u = make_user()
    assert db.add_prediction(dict(PRED, user_id=u["user_id"])) > 0
    assert db.add_house(house(), created_by=u["user_id"]) > 0


# ---------------------------------------------------------------- dòng lệnh quản lý tài khoản
def test_cli_them_doi_mat_khau_va_liet_ke(clean_db, monkeypatch, capsys):
    monkeypatch.setenv("NEW_PASSWORD", "mat-khau-tot-1")
    assert manage_users.main(["add", "quan_tri", "--role", "admin"]) == 0
    assert manage_users.main(["add", "quan_tri"]) == 1           # trùng tên
    assert "đã được dùng" in capsys.readouterr().err
    monkeypatch.setenv("NEW_PASSWORD", "mat-khau-moi-2")
    assert manage_users.main(["passwd", "quan_tri"]) == 0
    assert manage_users.main(["passwd", "khong_co"]) == 1
    assert auth.login("quan_tri", "mat-khau-moi-2")["role"] == "admin"
    assert manage_users.main(["list"]) == 0
    assert "quan_tri" in capsys.readouterr().out
    wipe_users()


def test_bootstrap_rejects_regular_account(monkeypatch):
    monkeypatch.setattr(db, "get_user_by_name", lambda name: {"role": "user"})
    with pytest.raises(ValueError, match="ADMIN_USERNAME"):
        auth.ensure_admin("someone", "mat-khau-tot-1")


def test_history_requires_owner():
    with pytest.raises(TypeError):
        db.list_predictions()
    with pytest.raises(ValueError):
        db.delete_prediction(1, owner_id=None)


def test_gioi_han_dang_nhap_theo_nguon(monkeypatch):
    from collections import OrderedDict
    monkeypatch.setattr(auth, "_source_windows", OrderedDict())
    monkeypatch.setattr(auth, "monotonic", lambda: 0)
    for _ in range(30):
        assert auth.allow_source_attempt("192.0.2.1")
    assert not auth.allow_source_attempt("192.0.2.1")
    assert auth.allow_source_attempt("192.0.2.2")
    assert not auth.allow_source_attempt(None)
    monkeypatch.setattr(auth, "monotonic", lambda: 59)
    assert not auth.allow_source_attempt("192.0.2.1")
    monkeypatch.setattr(auth, "monotonic", lambda: 60)
    assert auth.allow_source_attempt("192.0.2.1")


def test_thoi_gian_cho_tang_va_co_tran(clean_db):
    uid = make_user()["user_id"]
    for failures, maximum in ((4, 2), (5, 4), (80, 30)):
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("UPDATE users SET failed_logins = %s, locked_until = NULL WHERE user_id = %s",
                        (failures, uid))
        db.record_login_failure(uid, auth.MAX_ATTEMPTS, auth.MAX_WAIT_SECONDS)
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT TIMESTAMPDIFF(SECOND, NOW(), locked_until) AS seconds FROM users WHERE user_id = %s",
                        (uid,))
            assert maximum - 1 <= cur.fetchone()["seconds"] <= maximum
