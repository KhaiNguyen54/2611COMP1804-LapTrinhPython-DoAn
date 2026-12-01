"""Kiểm thử lấy dữ liệu trực tuyến bằng máy chủ HTTP giả chạy trên máy (không cần Internet).
Máy chủ giả nằm ở 127.0.0.1 nên các ca cần kết nối tới nó tạm coi 127.0.0.1 là địa chỉ công cộng;
các ca chặn SSRF chạy với chính sách thật."""
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import online

CSV = "Suburb,Rooms,Price\nRichmond,3,900000\nBrunswick,2,700000\nHawthorn,4,1500000\n"
CKAN_PACKAGES = {"success": True, "result": {"count": 2, "results": [
    {"name": "house-sales", "title": "House Sales", "notes": "Giao dịch nhà", "license_title": "CC-BY 4.0",
     "organization": {"title": "Cơ quan A"},
     "resources": [{"id": "r1", "name": "sales", "format": "CSV", "url": "{base}/files/sales.csv", "datastore_active": False},
                   {"id": "r2", "name": "api", "format": "", "url": "", "datastore_active": True},
                   {"id": "r3", "name": "pdf", "format": "PDF", "url": "{base}/x.pdf", "datastore_active": False}]},
    {"name": "only-pdf", "title": "Chỉ PDF", "resources": [{"id": "r4", "format": "PDF", "url": "x"}]}]}}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="text/csv", extra=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        path = self.path
        if path == "/data.csv":
            self._send(200, CSV)
        elif path == "/files/sales.csv":
            self._send(200, CSV)
        elif path == "/list.json":
            self._send(200, json.dumps([{"a": 1, "b": 2}, {"a": 3, "b": 4}]), "application/json")
        elif path == "/page.html":
            self._send(200, "<!DOCTYPE html><html><body>trang</body></html>", "text/html")
        elif path == "/redirect":
            self._send(302, "", extra={"Location": "/data.csv"})
        elif path == "/loop":
            self._send(302, "", extra={"Location": "/loop"})
        elif path == "/to-private":
            self._send(302, "", extra={"Location": f"http://10.0.0.5:{self.server.server_port}/data.csv"})
        elif path == "/to-bad-scheme":
            self._send(302, "", extra={"Location": "file:///etc/passwd"})
        elif path == "/missing":
            self._send(404, "no")
        elif path == "/big":
            self._send(200, "x" * (2 * 1024 * 1024))
        elif path == "/big-nolen":                      # không khai báo Content-Length: phải chặn trong lúc đọc
            self.send_response(200)
            self.send_header("Content-Type", "text/csv")
            self.end_headers()
            for _ in range(32):
                self.wfile.write(b"x" * 65536)
        elif path == "/slow":
            time.sleep(1.5)
            self._send(200, CSV)
        elif path.startswith("/api/3/action/package_search"):
            self._send(200, json.dumps(CKAN_PACKAGES).replace("{base}", base), "application/json")
        elif path.startswith("/api/3/action/datastore_search"):
            assert "resource_id=r2" in path and "limit=" in path
            self._send(200, json.dumps({"success": True, "result": {"total": 5, "fields": [], "records": [
                {"_id": 1, "Suburb": "Richmond", "Rooms": 3, "Price": 900000}, {"_id": 2, "Suburb": "Hawthorn", "Rooms": 4, "Price": 1500000}]}}),
                       "application/json")
        elif path.startswith("/ckan-error/api/3/action/"):
            self._send(200, json.dumps({"success": False, "error": {"message": "Not found", "__type": "NotFound"}}), "application/json")
        elif path.startswith("/not-ckan/api/3/action/"):
            self._send(200, "<html>không phải CKAN</html>", "text/html")
        else:
            self._send(404, "no")


@pytest.fixture(scope="module")
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture
def local_public(monkeypatch):
    """Chỉ cho các ca kiểm thử: coi 127.0.0.1 là công cộng để kết nối được tới máy chủ giả. 10.0.0.5 vẫn bị coi là nội bộ."""
    monkeypatch.setattr(online, "_is_public", lambda ip: ip == "127.0.0.1" or online.ipaddress.ip_address(ip).is_global)
    monkeypatch.setattr(online, "ALLOWED_PORTS", online.ALLOWED_PORTS + tuple(range(1024, 65536)))


# ---------------------------------------------------------------- chặn SSRF (chính sách thật)
@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost/", "http://localhost:8501/", "http://[::1]/", "http://0.0.0.0/",
    "http://10.0.0.1/", "http://192.168.1.1/", "http://172.16.0.1/", "http://169.254.169.254/latest/meta-data/",
    "http://2130706433/", "http://0x7f000001/", "http://127.1/", "http://[::ffff:127.0.0.1]/", "http://100.64.0.1/",
    "http://db:3306/", "http://127.0.0.1:3306/",
])
def test_chan_dia_chi_noi_bo(url):
    with pytest.raises(online.OnlineError):
        online.fetch(url)


@pytest.mark.parametrize("url, loi", [
    ("file:///etc/passwd", "http://"), ("ftp://example.com/x", "http://"), ("gopher://example.com", "http://"),
    ("javascript:alert(1)", "http://"), ("example.com/data.csv", "http://"), ("", "http://"), ("   ", "http://"), ("http://", "http://"),
    ("http://user:pw@example.com/", "tên đăng nhập"), ("http://:pw@example.com/", "tên đăng nhập"),
    ("http://example.com:22/", "Cổng 22"), ("http://example.com:3306/", "Cổng 3306"), ("http://example.com:99999/", "không hợp lệ"),
])
def test_chan_dia_chi_sai_dinh_dang_hoac_cong_la(url, loi, monkeypatch):
    monkeypatch.setattr(online, "_resolve", lambda host, port: ["93.184.216.34"])        # dù tên miền trỏ ra ngoài
    with pytest.raises(online.OnlineError, match=loi):                                   # và phải bị chặn đúng lý do
        online.fetch(url)


def test_khong_ha_tu_https_xuong_http(monkeypatch):
    monkeypatch.setattr(online, "_get_once", lambda url, deadline, max_bytes: (302, "http://example.com/data.csv", b"", ""))
    with pytest.raises(online.OnlineError, match="https xuống http"):
        online.fetch("https://example.com/data.csv")


def test_chan_khi_chi_mot_trong_cac_ip_la_noi_bo(monkeypatch):
    """Tên miền trả về cả IP công cộng lẫn IP nội bộ cũng bị chặn."""
    monkeypatch.setattr(online, "_resolve", lambda host, port: ["93.184.216.34", "10.0.0.5"])
    with pytest.raises(online.OnlineError, match="nội bộ"):
        online.fetch("https://vua-cong-cong-vua-noi-bo.example/")


def test_ten_mien_khong_ton_tai(monkeypatch):
    def boom(host, port):
        raise online.OnlineError("Không tìm thấy máy chủ")
    monkeypatch.setattr(online, "_resolve", boom)
    with pytest.raises(online.OnlineError, match="Không tìm thấy"):
        online.fetch("https://khong-co.example/")


# ---------------------------------------------------------------- tải về
def test_ten_mien_qua_dai_bao_loi_de_hieu():
    with pytest.raises(online.OnlineError, match="Tên máy chủ không hợp lệ hoặc quá dài"):
        online.load_url("http://" + "a" * 64 + ".example")


def test_chan_dai_dia_chi_nat64():
    assert not online._is_public("64:ff9b::")
    assert not online._is_public("64:ff9b:1::")


def test_tai_csv(server, local_public):
    body, ctype, final = online.fetch(server + "/data.csv")
    assert body.decode().startswith("Suburb,Rooms") and "csv" in ctype and final.endswith("/data.csv")
    df = online.load_url(server + "/data.csv")
    assert list(df.columns) == ["Suburb", "Rooms", "Price"] and len(df) == 3


def test_theo_chuyen_huong(server, local_public):
    assert online.fetch(server + "/redirect")[2].endswith("/data.csv")


def test_chuyen_huong_vong_lap_va_chuyen_den_noi_bo_bi_chan(server, local_public):
    with pytest.raises(online.OnlineError, match="quá"):
        online.fetch(server + "/loop")
    with pytest.raises(online.OnlineError, match="nội bộ"):
        online.fetch(server + "/to-private")             # máy chủ công cộng cố dẫn sang mạng nội bộ
    with pytest.raises(online.OnlineError):
        online.fetch(server + "/to-bad-scheme")


def test_loi_http_va_gioi_han_dung_luong(server, local_public):
    with pytest.raises(online.OnlineError, match="404"):
        online.fetch(server + "/missing")
    with pytest.raises(online.OnlineError, match="quá lớn"):
        online.fetch(server + "/big", max_bytes=1024 * 1024)
    assert len(online.fetch(server + "/big", max_bytes=3 * 1024 * 1024)[0]) == 2 * 1024 * 1024
    with pytest.raises(online.OnlineError, match="quá lớn"):                              # máy chủ không khai báo Content-Length
        online.fetch(server + "/big-nolen", max_bytes=1024 * 1024)


def test_het_thoi_gian_cho(server, local_public, monkeypatch):
    monkeypatch.setattr(online, "TIMEOUT", 0.3)
    with pytest.raises(online.OnlineError):
        online.fetch(server + "/slow")


def test_ket_noi_bi_tu_choi(local_public):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()      # cổng không có ai nghe
    with pytest.raises(online.OnlineError):
        online.fetch(f"http://127.0.0.1:{port}/x")


# ---------------------------------------------------------------- chuyển nội dung thành bảng
def test_json_dang_danh_sach_va_trang_web_va_noi_dung_rong(server, local_public):
    df = online.load_url(server + "/list.json")
    assert list(df.columns) == ["a", "b"] and df["a"].tolist() == [1, 3]
    with pytest.raises(online.OnlineError, match="trang web"):
        online.load_url(server + "/page.html")
    for bad in (b"", b"   \n", b"[]", b"{}", b'{"a": 1}', b"{khong phai json", b'{"success": false, "error": {"message": "hong"}}'):
        with pytest.raises(online.OnlineError):
            online.to_dataframe(bad, "application/json")


def test_json_long_nhau_va_datastore_ckan():
    nested = json.dumps({"meta": {"n": 2}, "data": [{"id": 1, "g": {"x": 5}}, {"id": 2, "g": {"x": 6}}]}).encode()
    assert online.to_dataframe(nested, "").columns.tolist() == ["id", "g.x"]
    ckan = json.dumps({"success": True, "result": {"records": [{"p": 1}, {"p": 2}], "total": 2}}).encode()
    assert online.to_dataframe(ckan, "application/json")["p"].tolist() == [1, 2]


# ---------------------------------------------------------------- CKAN
def test_ckan_tim_kiem_chi_giu_tai_nguyen_doc_duoc(server, local_public):
    found = online.ckan_search(server, "house price")
    assert [d["title"] for d in found] == ["House Sales"]            # bộ chỉ có PDF bị loại
    d = found[0]
    assert d["license"] == "CC-BY 4.0" and d["organization"] == "Cơ quan A" and d["url"].endswith("/dataset/house-sales")
    assert [(r["format"], r["datastore"]) for r in d["resources"]] == [("CSV", False), ("DATASTORE", True)]   # PDF bị loại
    with pytest.raises(online.OnlineError, match="từ khóa"):
        online.ckan_search(server, "   ")


def test_ckan_nap_tai_nguyen_csv_va_datastore(server, local_public):
    res = online.ckan_search(server, "house")[0]["resources"]
    df, note = online.ckan_load_resource(server, res[0])
    assert len(df) == 3 and note == ""
    df, note = online.ckan_load_resource(server, res[1])
    assert df.columns.tolist() == ["Suburb", "Rooms", "Price"] and "2/5" in note and "giới hạn" in note   # bỏ cột _id, báo khi bị cắt
    with pytest.raises(online.OnlineError):
        online.ckan_load_resource(server, {"id": "x", "datastore": False, "url": ""})


def test_ckan_bao_loi_de_hieu(server, local_public):
    with pytest.raises(online.OnlineError, match="Not found"):
        online.ckan_search(server + "/ckan-error", "x")
    with pytest.raises(online.OnlineError, match="không phải cổng dữ liệu CKAN"):
        online.ckan_search(server + "/not-ckan", "x")
    with pytest.raises(online.OnlineError, match="nội bộ"):
        online.ckan_search("http://192.168.1.10", "x")               # cổng tự nhập cũng qua kiểm tra SSRF
