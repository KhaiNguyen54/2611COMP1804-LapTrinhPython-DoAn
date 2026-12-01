"""Quản lý tài khoản bằng dòng lệnh (dùng khi quên mật khẩu quản trị hoặc cần tạo tài khoản từ máy chủ).

  python manage_users.py list
  python manage_users.py add TEN [--role admin]     # hỏi mật khẩu, không hiện trên màn hình
  python manage_users.py passwd TEN                 # đặt lại mật khẩu và mở khóa tài khoản
Trong Docker:  docker compose exec app python manage_users.py passwd admin
Mật khẩu chỉ nhập qua dòng nhắc (hoặc biến môi trường NEW_PASSWORD cho script tự động), không nhận qua tham số dòng lệnh."""
import argparse
import getpass
import os
import sys

import auth
import db


def _password() -> str:
    pw = os.environ.get("NEW_PASSWORD")
    if pw:
        return pw
    p1, p2 = getpass.getpass("Mật khẩu: "), getpass.getpass("Nhập lại mật khẩu: ")
    if p1 != p2:
        raise ValueError("Hai lần nhập mật khẩu không khớp.")
    return p1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    a = sub.add_parser("add")
    a.add_argument("username")
    a.add_argument("--role", choices=db.ROLES, default="user")
    sub.add_parser("passwd").add_argument("username")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "list":
            for u in db.list_users():
                print(f"{u['user_id']:>4}  {u['username']:<30} {u['role']:<6} đăng nhập gần nhất: {u['last_login'] or '-'}"
                      + ("  [đang khóa]" if u["locked"] else ""))
        elif args.cmd == "add":
            uid = auth.register(args.username, _password(), args.role)
            print(f"Đã tạo tài khoản mã {uid} ({auth.normalize_username(args.username)}, {args.role}).")
        else:
            row = db.get_user_by_name(auth.normalize_username(args.username))
            if row is None:
                raise ValueError("Không có tài khoản này.")
            auth.admin_set_password(row["user_id"], _password())
            print("Đã đặt lại mật khẩu và mở khóa tài khoản.")
    except (ValueError, db.DBError) as e:
        print(f"Lỗi: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
