"""
Lệnh hỗ trợ quay demo cho các tính năng máy chủ đã có nhưng web chưa có nút bấm.

    python tools/demo_api.py <email> ngan-sach-tro-choi 1     # ngân sách nhóm Trò chơi, đơn vị phút
    python tools/demo_api.py <email> them-con "Bé Na"          # thêm hồ sơ trẻ thứ hai
    python tools/demo_api.py <email> thiet-bi                  # liệt kê hồ sơ trẻ và thiết bị
    python tools/demo_api.py <email> go-thiet-bi <device_id>   # thu hồi thiết bị

Máy chủ mặc định https://127.0.0.1:8443, đổi bằng biến OGK_DEMO_SERVER. Không kiểm tra chứng chỉ vì là
chứng chỉ tự ký trên chính máy này: chỉ dùng khi demo.
"""

import getpass
import json
import os
import ssl
import sys
import urllib.error
import urllib.request

SERVER = os.getenv("OGK_DEMO_SERVER", "https://127.0.0.1:8443").rstrip("/") + "/api/v1"
_CONTEXT = ssl.create_default_context()
_CONTEXT.check_hostname = False
_CONTEXT.verify_mode = ssl.CERT_NONE
_HEADERS = {"Content-Type": "application/json"}


def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(SERVER + path, data=data, method=method, headers=_HEADERS)
    try:
        with urllib.request.urlopen(request, context=_CONTEXT, timeout=15) as response:
            return json.loads(response.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as error:
        sys.exit(f"Lỗi {error.code}: {error.read().decode('utf-8', errors='replace')}")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    email, action, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    password = os.getenv("OGK_DEMO_PASSWORD") or getpass.getpass("Mật khẩu phụ huynh: ")
    login = call("POST", "/auth/login", {"email": email, "password": password})
    _HEADERS["Authorization"] = f"Bearer {login['access_token']}"
    _HEADERS["X-CSRF-Token"] = login["csrf_token"]
    children = call("GET", "/auth/me")["children"]

    if action == "ngan-sach-tro-choi":
        child_id = children[0]["id"]
        budgets = call("GET", f"/policy/{child_id}")["app_budgets"]
        budgets["GAMES"] = int(args[0])
        result = call("PUT", f"/policy/{child_id}", {"app_budgets": budgets})
        print("Ngân sách mới:", result["app_budgets"], "· phiên bản chính sách:", result["version"])
    elif action == "them-con":
        child = call("POST", "/auth/children", {"child_name": args[0]})
        print("Đã thêm hồ sơ:", json.dumps(child, ensure_ascii=False))
    elif action == "thiet-bi":
        print(json.dumps(children, ensure_ascii=False, indent=2))
    elif action == "go-thiet-bi":
        print(json.dumps(call("POST", f"/enroll/revoke/{args[0]}"), ensure_ascii=False))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
