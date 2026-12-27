"""
Điểm khởi chạy của OGK-Agent.exe (bản cài đặt).

- Không tham số: được Windows Service Control Manager gọi -> chạy dịch vụ OGKAgentService.
- Có tham số (--run ...): chạy agent, giống `python service.py ...`.
"""
import os
import runpy
import sys

# Bản --noconsole không có stdout/stderr
for _name in ("stdout", "stderr"):
    if getattr(sys, _name) is None:
        setattr(sys, _name, open(os.devnull, "w", encoding="utf-8"))

# Không để agent ghi dữ liệu vào Program Files khi chưa đặt biến môi trường
os.environ.setdefault(
    "OGK_AGENT_DATA_DIR", os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "OpenGuardKids")
)

if len(sys.argv) > 1:
    runpy.run_module("service", run_name="__main__", alter_sys=True)
else:
    import servicemanager

    import service

    servicemanager.Initialize()
    servicemanager.PrepareToHostSingle(service.OGKWindowsService)
    servicemanager.StartServiceCtrlDispatcher()
