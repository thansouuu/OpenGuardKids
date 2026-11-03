# File: agent_state.py
"""Dữ liệu khởi tạo trên máy con (đồng bộ cấu trúc với ChildAgent.jsx)."""

from typing import Any, Dict

INITIAL_AGENT_STATE: Dict[str, Any] = {
    "parent": {"name": "Nguyễn Thị Mai"},
    "child": {
        "id": 1,
        "name": "Bé An (Lớp 8)",
        "device": {"name": "PC-PhongHoc", "isOnline": True},
        "screenTime": {
            "entertainmentUsedMinutes": 45,
            "entertainmentLimitMinutes": 60,
            "studyUsedMinutes": 130,
        },
    },
    "policies": {"curfewStart": "22:00", "curfewEnd": "06:00"},
    "agent": {
        "device": None,
        "wsConnected": False,
        "locked": False,
        "notice": None,
    },
    "allowedSchedules": [
        {
            "id": "sched_study",
            "title": "Phần mềm học tập",
            "timeRange": "Cả ngày tới 21:00",
            "status": "Đang mở",
            "category": "STUDY",
        },
        {
            "id": "sched_ent",
            "title": "Giải trí",
            "timeRange": "Tối đa 60 phút/ngày",
            "status": "Sắp hết",
            "category": "ENTERTAINMENT",
        },
        {
            "id": "sched_game",
            "title": "Game",
            "timeRange": "Mở lại T7 lúc 19:00",
            "status": "Đang đóng",
            "category": "GAME",
        },
    ],
    "dnsRecentEvents": [
        {
            "domain": "casino-sim-01.example.com",
            "time": "14:20:15",
            "action": "BLOCKED",
            "reason": "Danh mục Cờ bạc độc hại",
            "ruleBy": "Nguyễn Thị Mai",
        },
        {
            "domain": "gamevui.vn",
            "time": "14:21:10",
            "action": "BLOCKED",
            "reason": "Tạm khóa trong khung giờ học bài",
            "ruleBy": "Nguyễn Thị Mai",
        },
        {
            "domain": "google.com",
            "time": "14:22:05",
            "action": "SAFESEARCH",
            "reason": "Ép IP VIP tìm kiếm an toàn",
            "ruleBy": "Hệ thống mặc định",
        },
        {
            "domain": "chinhphu.vn",
            "time": "14:25:30",
            "action": "ALLOWED",
            "reason": "Danh sách miễn trừ cố định",
            "ruleBy": "Hệ thống ưu tiên",
        },
        {
            "domain": "hcmus.edu.vn",
            "time": "14:30:10",
            "action": "ALLOWED",
            "reason": "Cổng thông tin trường học",
            "ruleBy": "Hệ thống ưu tiên",
        },
    ],
    "webCategories": [
        {
            "id": "adult",
            "name": "Nội dung người lớn",
            "status": "BLOCK",
            "reason": "Không phù hợp với lứa tuổi học sinh",
        },
        {
            "id": "gambling",
            "name": "Cờ bạc",
            "status": "BLOCK",
            "reason": "Ngăn chặn cá cược và lừa đảo trên mạng",
        },
        {
            "id": "violence",
            "name": "Bạo lực",
            "status": "BLOCK",
            "reason": "Bảo vệ tâm lý và sự phát triển lành mạnh",
        },
        {
            "id": "social",
            "name": "Mạng xã hội",
            "status": "LIMIT",
            "reason": "Hạn chế trong giờ học để con tập trung",
        },
    ],
    "policyChangeLogs": [
        {
            "id": "log_1",
            "time": "Hôm nay, 08:30",
            "actor": "Nguyễn Thị Mai",
            "action": "Đặt giới hạn giải trí 60 phút/ngày",
        },
        {
            "id": "log_2",
            "time": "Hôm qua, 21:15",
            "actor": "Nguyễn Thị Mai",
            "action": "Bật chế độ tìm kiếm an toàn SafeSearch & YouTube Hạn chế",
        },
    ],
    "requestsHistory": [
        {
            "id": "req_9921",
            "type": "TIME_EXTENSION",
            "title": "Xin thêm 15 phút",
            "value": "15 phút",
            "reason": "Con cần thêm 15 phút để hoàn thành bài nộp cho thầy",
            "createdAt": "5 phút trước",
            "status": "PENDING",
            "parentReply": "",
        },
        {
            "id": "req_9918",
            "type": "UNBLOCK_WEB",
            "title": 'Xin mở "puzzle-kids.com"',
            "value": "puzzle-kids.com",
            "reason": "Con đã làm xong bài tập rồi ạ.",
            "createdAt": "Hôm qua",
            "status": "APPROVED",
            "parentReply": "Mẹ đồng ý mở cho con giải trí 30 phút nhé.",
        },
    ],
}