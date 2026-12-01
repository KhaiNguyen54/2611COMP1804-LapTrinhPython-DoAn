"""Lấy dữ liệu trực tuyến: tải CSV/JSON từ một đường dẫn, và tìm/nạp bộ dữ liệu từ cổng dữ liệu mở CKAN (vd. data.gov.au).

Máy chủ ứng dụng sẽ tự gọi địa chỉ do người dùng nhập, nên module này chặn các rủi ro của việc đó (SSRF):
- chỉ http/https, cổng 80/443/8080/8443, không cho phép user:pass@ trong địa chỉ;
- mọi địa chỉ IP của tên miền đều phải là IP công cộng (chặn localhost, mạng nội bộ, link-local như 169.254.169.254, v.v.);
- kết nối thẳng tới đúng IP đã kiểm tra (không phân giải lại lần hai, tránh DNS rebinding) nhưng vẫn kiểm tra chứng chỉ HTTPS theo tên miền;
- tự xử lý chuyển hướng (tối đa 3 lần) và kiểm tra lại từng chặng, không cho hạ từ https xuống http;
- giới hạn dung lượng tải về và tổng thời gian.
Không dùng thư viện ngoài (chỉ thư viện chuẩn + pandas)."""
import http.client
import ipaddress
import json
import socket
import ssl
import time
import urllib.parse

import pandas as pd

import automl

MAX_BYTES = 20 * 1024 * 1024
TIMEOUT = 15            # giây cho mỗi thao tác mạng
DEADLINE = 40           # tổng số giây tối đa cho một lần tải
MAX_REDIRECTS = 3
ALLOWED_PORTS = (80, 443, 8080, 8443)
USER_AGENT = "price-prediction-app/1.0 (hoc-tap)"
CKAN_PORTALS = {"data.gov.au (Chính phủ Úc)": "https://data.gov.au/data"}
DATASTORE_LIMIT = 20_000
NAT64_PREFIXES = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))


class OnlineError(ValueError):
    """Lỗi khi lấy dữ liệu trực tuyến; thông điệp dành cho người dùng cuối."""


# ---------------------------------------------------------------- kiểm tra địa chỉ
def _is_public(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address):
        if any(addr in network for network in NAT64_PREFIXES):
            return False
        if addr.ipv4_mapped:
            addr = addr.ipv4_mapped
    return addr.is_global and not addr.is_multicast


def _resolve(host: str, port: int) -> list:
    try:
        if ":" not in host and len(host.encode("idna").rstrip(b".")) > 253:
            raise UnicodeError
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except UnicodeError:
        raise OnlineError("Tên máy chủ không hợp lệ hoặc quá dài.") from None
    except socket.gaierror:
        raise OnlineError(f"Không tìm thấy máy chủ '{host}'. Kiểm tra lại địa chỉ.") from None
    ips = []
    for info in infos:
        ip = info[4][0].split("%")[0]
        if ip not in ips:
            ips.append(ip)
    return ips


def _check(url: str):
    """Kiểm tra địa chỉ, trả về (parsed, port, danh sách IP đã kiểm tra). Vi phạm -> OnlineError."""
    try:
        p = urllib.parse.urlsplit(url.strip())
        port = p.port
    except ValueError:
        raise OnlineError("Địa chỉ không hợp lệ.") from None
    if p.scheme not in ("http", "https") or not p.hostname:
        raise OnlineError("Chỉ nhận địa chỉ http:// hoặc https://.")
    if p.username or p.password:
        raise OnlineError("Địa chỉ không được chứa tên đăng nhập/mật khẩu.")
    port = port or (443 if p.scheme == "https" else 80)
    if port not in ALLOWED_PORTS:
        raise OnlineError(f"Cổng {port} không được phép (chỉ {', '.join(map(str, ALLOWED_PORTS))}).")
    ips = _resolve(p.hostname, port)
    if not ips or not all(_is_public(ip) for ip in ips):
        raise OnlineError("Địa chỉ này trỏ tới mạng nội bộ hoặc địa chỉ không công khai nên bị chặn.")
    return p, port, ips


# ---------------------------------------------------------------- tải về
class _Pinned:
    """Mixin: kết nối thẳng tới IP đã kiểm tra thay vì phân giải lại tên miền."""
    _ips = ()

    def _open_socket(self):
        last = None
        for ip in self._ips:
            try:
                return socket.create_connection((ip, self.port), self.timeout)
            except OSError as e:
                last = e
        raise last or OSError("không kết nối được")


class _HTTP(_Pinned, http.client.HTTPConnection):
    def connect(self):
        self.sock = self._open_socket()


class _HTTPS(_Pinned, http.client.HTTPSConnection):
    def connect(self):
        self.sock = self._context.wrap_socket(self._open_socket(), server_hostname=self.host)


def _too_big(max_bytes: int) -> OnlineError:
    return OnlineError(f"Tệp quá lớn (giới hạn {max_bytes // 1024 // 1024} MB).")


def _read_body(resp, deadline: float, max_bytes: int) -> bytes:
    """Đọc thân phản hồi theo khối, dừng khi quá hạn hoặc vượt dung lượng cho phép."""
    declared = resp.getheader("Content-Length")
    if declared and declared.isdigit() and int(declared) > max_bytes:
        raise _too_big(max_bytes)
    chunks, size = [], 0
    while True:
        if time.monotonic() > deadline:
            raise OnlineError("Tải quá lâu nên đã dừng.")
        chunk = resp.read(64 * 1024)
        if not chunk:
            return b"".join(chunks)
        size += len(chunk)
        if size > max_bytes:
            raise _too_big(max_bytes)
        chunks.append(chunk)


def _get_once(url: str, deadline: float, max_bytes: int):
    p, port, ips = _check(url)
    cls = _HTTPS if p.scheme == "https" else _HTTP
    conn = cls(p.hostname, port, timeout=TIMEOUT)
    conn._ips = ips
    path = (p.path or "/") + (("?" + p.query) if p.query else "")
    try:
        conn.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept": "text/csv,application/json,*/*;q=0.5",
                                           "Accept-Encoding": "identity", "Connection": "close"})
        resp = conn.getresponse()
        if resp.status in (301, 302, 303, 307, 308):
            return resp.status, resp.getheader("Location"), b"", ""
        if resp.status != 200:
            raise OnlineError(f"Máy chủ trả về lỗi {resp.status} {resp.reason}.")
        body = _read_body(resp, deadline, max_bytes)
        return 200, None, body, resp.getheader("Content-Type") or ""
    except (OSError, http.client.HTTPException, ssl.SSLError) as e:
        if isinstance(e, ssl.SSLCertVerificationError):
            raise OnlineError("Chứng chỉ HTTPS của máy chủ không hợp lệ.") from None
        raise OnlineError(f"Không tải được dữ liệu: {type(e).__name__}.") from None
    finally:
        conn.close()


def fetch(url: str, max_bytes: int = MAX_BYTES):
    """Tải một địa chỉ. Trả về (nội dung bytes, content-type, địa chỉ cuối cùng sau chuyển hướng)."""
    deadline = time.monotonic() + DEADLINE
    for _ in range(MAX_REDIRECTS + 1):
        status, location, body, ctype = _get_once(url, deadline, max_bytes)
        if status == 200:
            return body, ctype, url
        if not location:
            raise OnlineError("Máy chủ chuyển hướng nhưng không cho biết địa chỉ mới.")
        nxt = urllib.parse.urljoin(url, location)
        if url.lower().startswith("https://") and nxt.lower().startswith("http://"):
            raise OnlineError("Máy chủ chuyển hướng từ https xuống http nên bị chặn.")
        url = nxt
    raise OnlineError(f"Chuyển hướng quá {MAX_REDIRECTS} lần.")


# ---------------------------------------------------------------- chuyển nội dung thành bảng
_LIST_KEYS = ("records", "data", "items", "results", "rows", "result")


def _find_records(obj):
    """Tìm danh sách bản ghi (list các dict) trong JSON: CKAN datastore, {'data': [...]}, hoặc list thuần."""
    if isinstance(obj, list):
        return obj if obj and all(isinstance(x, dict) for x in obj) else None
    if isinstance(obj, dict):
        for k in _LIST_KEYS:
            if k in obj:
                found = _find_records(obj[k])
                if found is not None:
                    return found
        lists = [v for v in obj.values() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)]
        if len(lists) == 1:
            return lists[0]
    return None


def to_dataframe(data: bytes, content_type: str = "") -> pd.DataFrame:
    """CSV hoặc JSON -> DataFrame. Trang web (HTML) và dữ liệu rỗng/không đọc được -> OnlineError."""
    head = data[:2048].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    ctype = (content_type or "").lower()
    if head.startswith((b"<!doctype html", b"<html")) or "text/html" in ctype:
        raise OnlineError("Đường dẫn trả về một trang web, không phải tệp CSV/JSON. Hãy dùng đường dẫn tải trực tiếp tới dữ liệu.")
    if head.startswith((b"{", b"[")) or "json" in ctype:
        try:
            obj = json.loads(data.decode("utf-8-sig"))
        except (ValueError, UnicodeDecodeError):
            raise OnlineError("Nội dung JSON không đọc được.") from None
        if isinstance(obj, dict) and obj.get("success") is False:
            raise OnlineError("Cổng dữ liệu báo lỗi: " + str((obj.get("error") or {}).get("message", "không rõ")))
        recs = _find_records(obj)
        df = pd.json_normalize(recs) if recs is not None else None
        if df is None or df.empty:
            raise OnlineError("Không thấy danh sách bản ghi trong JSON. Cần dạng [{...}, {...}] hoặc {\"records\": [...]}.")
        return df
    try:
        return automl.read_csv_bytes(data)
    except ValueError as e:
        raise OnlineError(str(e)) from None


def load_url(url: str) -> pd.DataFrame:
    body, ctype, _ = fetch(url)
    return to_dataframe(body, ctype)


# ---------------------------------------------------------------- cổng dữ liệu mở CKAN
def _ckan_call(base: str, action: str, **params) -> dict:
    url = base.rstrip("/") + "/api/3/action/" + action + "?" + urllib.parse.urlencode(params)
    body, _, _ = fetch(url, max_bytes=5 * 1024 * 1024)
    try:
        obj = json.loads(body.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        raise OnlineError("Địa chỉ này không phải cổng dữ liệu CKAN (không trả về JSON).") from None
    if not isinstance(obj, dict) or "success" not in obj:
        raise OnlineError("Địa chỉ này không phải cổng dữ liệu CKAN.")
    if not obj["success"]:
        raise OnlineError("Cổng dữ liệu báo lỗi: " + str((obj.get("error") or {}).get("message", "không rõ")))
    return obj["result"]


def ckan_search(base: str, query: str, rows: int = 10) -> list:
    """Tìm bộ dữ liệu. Mỗi phần tử: {title, organization, license, notes, url, resources: [{id, name, format, url, datastore}]}
    chỉ gồm tài nguyên đọc được (CSV, JSON hoặc có datastore)."""
    q = (query or "").strip()
    if not q:
        raise OnlineError("Nhập từ khóa để tìm (vd. house price, property sales).")
    res = _ckan_call(base, "package_search", q=q, rows=max(1, min(int(rows), 50)))
    out = []
    for pkg in res.get("results", []):
        resources = []
        for r in pkg.get("resources", []):
            fmt = (r.get("format") or "").strip().upper()
            if r.get("datastore_active") or fmt in ("CSV", "JSON"):
                resources.append({"id": r.get("id"), "name": r.get("name") or r.get("id"), "format": fmt or "DATASTORE",
                                  "url": r.get("url"), "datastore": bool(r.get("datastore_active"))})
        if resources:
            out.append({"title": pkg.get("title") or pkg.get("name"), "organization": (pkg.get("organization") or {}).get("title", ""),
                        "license": pkg.get("license_title") or "không ghi",
                        "notes": (pkg.get("notes") or "")[:300],
                        "url": base.rstrip("/") + "/dataset/" + str(pkg.get("name", "")), "resources": resources})
    return out


def ckan_load_resource(base: str, resource: dict, limit: int = DATASTORE_LIMIT):
    """Nạp một tài nguyên. Trả về (DataFrame, ghi chú). Có datastore thì lấy tối đa `limit` dòng đầu."""
    if resource.get("datastore"):
        res = _ckan_call(base, "datastore_search", resource_id=resource["id"], limit=int(limit))
        recs = res.get("records") or []
        if not recs:
            raise OnlineError("Tài nguyên này không có dòng dữ liệu nào.")
        df = pd.DataFrame(recs).drop(columns=["_id", "_full_text"], errors="ignore")
        total = int(res.get("total") or len(df))
        note = f"Đã lấy {len(df):,}/{total:,} dòng" + (" (chỉ lấy phần đầu do giới hạn)." if total > len(df) else ".")
        return df, note
    if not resource.get("url"):
        raise OnlineError("Tài nguyên này không có đường dẫn tải.")
    return load_url(resource["url"]), ""
