"""
Module: agent/service.py (điểm vào dòng lệnh / dịch vụ; mã lõi nằm trong package agent_core/)
Mục đích: Hợp nhất toàn bộ kiến trúc OGK-Agent trên Windows (Mục 2.1, 2.2, 2.3, F1-F5, NT1-NT6):
  1. OGKAgentOrchestrator    : Điều phối viên trung tâm kết nối DNSProxyServer + BlockServer + ScreenTimeManager
                               (vòng tick nền) + LocalAgentCache (+ bộ ghi sự kiện nền) + AgentSyncClient
                               (heartbeat + WebSocket) + LocalIPCServer + TrayUIManager.
  2. SessionProcessLauncher  : Giám sát chạy agent TRONG PHIÊN ĐĂNG NHẬP CỦA TRẺ với token SYSTEM nhân bản (AG-22).
  3. OGKWindowsService       : Dịch vụ Windows (pywin32) chạy dưới LocalSystem + Service Recovery Options (Mục 2.2).
  4. Chống lạm dụng (F5)     : Tuyệt đối không có chế độ ẩn. Nếu Tray UI không thể hiển thị biểu tượng, Agent tự dừng.

KIẾN TRÚC SESSION 0 (AG-22): các lời gọi Win32 gắn với phiên đăng nhập (GetForegroundWindow, GetLastInputInfo,
LockWorkStation) không hoạt động đúng trong phiên 0 của Windows Service. Vì vậy dịch vụ (SYSTEM) chỉ làm "người giám
sát": nó chạy tiến trình agent (`service.py --run --user-session ...`) trong phiên đăng nhập đang hoạt động bằng
token SYSTEM nhân bản sang phiên đó (như các phần mềm quản lý phụ huynh thương mại). Nhờ vậy agent thấy cửa sổ/khóa
máy được, mà tài khoản trẻ (không phải Administrator) không kết thúc được tiến trình và không ghi được CSDL (F5).
Có thể chạy thủ công cho demo/dev: `python service.py --run` (thêm `--enforce` để khóa máy thật).
"""

import argparse
import os
import sys
import time

_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _AGENT_DIR not in sys.path:  # cần khi chạy dưới pythonservice.exe (không tự thêm thư mục script vào sys.path)
    sys.path.insert(0, _AGENT_DIR)

from agent_core.dns_adapters import restore_dns_all, set_dns_to_localhost_all  # noqa: F401  (tương thích ngược)
from agent_core.orchestrator import OGKAgentOrchestrator
from agent_core.session_launcher import (  # noqa: F401  (tương thích ngược)
    NO_ACTIVE_SESSION,
    SessionProcessLauncher,
    Win32SessionApi,
    Win32UserSessionApi,
    build_child_ui_command,
    build_session_agent_command,
    find_pythonw,
)
from agent_core.settings import (
    DEFAULT_IPC_PORT,
    DEFAULT_SERVER_URL,
    EXIT_TRAY_UNAVAILABLE,
    configure_logging,
    default_data_dir,
)
from agent_core.windows_service import OGKWindowsServiceBase, configure_scm_recovery_options  # noqa: F401

if OGKWindowsServiceBase is not None:
    import win32serviceutil

    class OGKWindowsService(OGKWindowsServiceBase):
        """Phải khai báo ở ĐÂY: pywin32 đăng ký dịch vụ theo tên module của lớp (`service.OGKWindowsService`)."""
else:
    OGKWindowsService = None


def dns_points_to_agent(args) -> bool:
    """DNS các card mạng có trỏ về agent không: agent tự đổi (--manage-dns) hoặc dịch vụ đổi hộ (--user-session)."""
    if args.manage_dns and not args.user_session:
        return True
    return bool(args.user_session) and os.getenv("OGK_MANAGE_DNS", "1") != "0"


def _run_forever(args) -> None:
    """Chạy agent trong phiên đăng nhập hiện tại cho tới khi nhấn Ctrl+C (hoặc bị dịch vụ dừng)."""
    agent = OGKAgentOrchestrator(
        server_url=args.server,
        dns_port=args.dns_port,
        ipc_port=args.ipc_port,
        enforce=args.enforce,
        # Trang giải thích chặn web BẬT MẶC ĐỊNH khi chạy thật (HTTP cổng 80 + HTTPS cổng 443); tắt bằng --no-block-page
        start_block_server=not args.no_block_page,
        block_server_port=args.block_port or 80,
        start_block_https=not args.no_block_page and not args.no_block_https,
        # Hộp thoại giải thích khi chặn ứng dụng (NT4); tắt bằng --no-block-popup
        show_block_popups=not args.no_block_popup,
        # Khi do dịch vụ khởi chạy (--user-session) thì DNS card mạng do dịch vụ SYSTEM quản lý
        manage_dns_adapters=args.manage_dns and not args.user_session,
        publish_ipc_endpoint=True,
        strict_acl=args.strict_acl,
        block_doh=args.block_doh,
        # G1 #4: chỉ chặn DNS ngoài cổng 53 khi DNS của máy đã trỏ về agent (--manage-dns, hoặc dịch vụ lo DNS),
        # nếu không cả máy mất DNS
        block_plain_dns=args.block_doh and dns_points_to_agent(args),
        detect_bypass=not args.no_detect_bypass,  # NC-9: chỉ ĐỌC trạng thái hệ thống và báo, không đổi gì
        # Nhóm CHỐT chế độ khi mất kết nối quá hạn: SAFE_EDUCATIONAL (giữ lọc an toàn + học tập, giải trí tối đa 30/45 phút)
        offline_expiry_days=args.offline_days,
        expiry_mode="SAFE_EDUCATIONAL",
        # F5 chống chạy ẩn: biểu tượng khay phải báo "đang hiển thị" đều đặn, nếu không agent tự dừng.
        # Đặt 0 (--no-tray-watchdog) chỉ để phát triển khi KHÔNG mở giao diện trẻ.
        require_tray_report_seconds=(args.tray_watchdog_seconds if args.tray_watchdog_seconds > 0 else None),
    )
    agent.start(start_dns_socket=True, start_background_heartbeat=True)
    print(f"✔ OGK-Agent đang chạy. IPC: 127.0.0.1:{agent.ipc_server.port} · DNS: 127.0.0.1:{args.dns_port} · "
          f"enforce={args.enforce} · đã ghép đôi={bool(agent.cache.load_device_credentials())}")
    print(f"   Thông tin kết nối cho tray: {os.path.join(agent.public_dir, 'ipc.json')}")
    wd = agent.require_tray_report_seconds
    print(f"   Watchdog F5: {'BẬT, cần mở giao diện trẻ trong ' + str(int(wd)) + ' giây, nếu không agent tự dừng' if wd else 'TẮT (chỉ dùng khi phát triển)'}.")
    print("   Nhấn Ctrl+C để dừng.")
    try:
        while agent.is_running:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        agent.stop()
        print("✅ Đã dừng OGK-Agent.")
    if agent.exit_reason == "tray_unavailable":
        sys.exit(EXIT_TRAY_UNAVAILABLE)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    # Quản lý dịch vụ Windows: python service.py service install|start|stop|restart|remove  (cần Administrator)
    if len(sys.argv) > 1 and sys.argv[1] == "service":
        if OGKWindowsService is None:
            sys.exit("Thiếu pywin32: pip install pywin32")
        win32serviceutil.HandleCommandLine(OGKWindowsService, argv=[sys.argv[0]] + sys.argv[2:])
        sys.exit(0)

    parser = argparse.ArgumentParser(description="OpenGuard Kids Agent")
    parser.add_argument("--run", action="store_true", help="Chạy liên tục (thay vì kiểm tra nhanh)")
    parser.add_argument("--enforce", action="store_true", help="Cho phép khóa máy / thu nhỏ / kết thúc ứng dụng thật")
    parser.add_argument("--server", default=DEFAULT_SERVER_URL)
    parser.add_argument("--dns-port", type=int, default=10053)
    parser.add_argument("--ipc-port", type=int, default=DEFAULT_IPC_PORT)
    parser.add_argument("--block-port", type=int, default=None, help="Cổng HTTP của trang giải thích chặn (mặc định 80)")
    parser.add_argument("--no-block-page", action="store_true", help="Không chạy trang giải thích chặn web (mặc định có)")
    parser.add_argument("--no-block-https", action="store_true", help="Chỉ chạy trang giải thích HTTP, không mở cổng HTTPS 443")
    parser.add_argument("--no-block-popup", action="store_true", help="Không hiện hộp thoại giải thích khi chặn ứng dụng")
    parser.add_argument("--manage-dns", action="store_true", help="Trỏ DNS card mạng về 127.0.0.1 (cần Administrator, --dns-port 53)")
    parser.add_argument("--user-session", action="store_true", help="Do dịch vụ khởi chạy trong phiên người dùng (ghi log ra tệp, dịch vụ lo DNS card mạng)")
    parser.add_argument("--strict-acl", action="store_true", help="Gỡ kế thừa quyền thư mục dữ liệu; chỉ SYSTEM/Administrators được ghi")
    parser.add_argument("--block-doh", action="store_true",
                        help="NC-10: chặn DoH/DoT ở tầng mạng bằng Windows Firewall (cần Administrator; chỉ dùng trên máy ảo/máy thật có chủ đích). "
                             "Khi DNS của máy trỏ về agent (--manage-dns hoặc chạy dạng dịch vụ) thì chặn thêm DNS ngoài qua cổng 53")
    parser.add_argument("--no-detect-bypass", action="store_true",
                        help="NC-9: tắt phát hiện VPN / proxy / đổi DNS (mặc định bật, chỉ báo cho phụ huynh)")
    parser.add_argument("--offline-days", type=float, default=7.0,
                        help="Số ngày mất kết nối tới server thì áp dụng chế độ hết hạn SAFE_EDUCATIONAL (mặc định 7)")
    parser.add_argument("--tray-watchdog-seconds", type=float, default=180.0,
                        help="F5: agent tự dừng nếu biểu tượng khay không báo hiển thị trong số giây này (mặc định 180)")
    parser.add_argument("--no-tray-watchdog", dest="tray_watchdog_seconds", action="store_const", const=0.0,
                        help="Tắt watchdog F5 (CHỈ để phát triển khi không mở giao diện trẻ)")
    parser.add_argument("--verbose", action="store_true")
    cli = parser.parse_args()
    configure_logging(
        cli.verbose,
        log_file=os.path.join(default_data_dir(), "agent-session.log") if cli.user_session else None,
    )

    if cli.run:
        _run_forever(cli)
    else:
        print("=" * 72)
        print("🛡️ KHỞI CHẠY HỢP NHẤT OPENGUARD KIDS AGENT (ORCHESTRATOR MODE)")
        print("=" * 72)
        agent = OGKAgentOrchestrator(dns_port=cli.dns_port)
        agent.start(start_dns_socket=True, start_background_heartbeat=False)
        print(f"✔ Biểu tượng Tray UI hiển thị minh bạch (NT1): {agent.tray_ui.is_icon_visible}")
        print(f"✔ Kênh IPC cục bộ (có Token bảo vệ): 127.0.0.1:{agent.ipc_server.port}")
        print(f"✔ Trạng thái hiện hành: {agent.get_live_agent_status()}")
        agent.stop()
        print("✅ Đã kiểm tra khởi động và dừng Agent an toàn.")
