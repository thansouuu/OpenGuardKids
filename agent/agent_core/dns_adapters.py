"""
Module: agent_core/dns_adapters.py
Mục đích: Đổi DNS các card mạng về 127.0.0.1 và khôi phục DHCP (dùng chung cho orchestrator và dịch vụ Windows).
"""

from typing import List


def set_dns_to_localhost_all() -> List[str]:
    from dns_proxy import adapter_config

    changed = []
    for adapter in adapter_config.get_active_adapters():
        if adapter_config.set_dns_to_localhost(adapter):
            changed.append(adapter)
    return changed


def cover_new_adapters(covered: List[str]) -> List[str]:
    """Trỏ DNS cho card mạng vừa hoạt động (vd. Wi-Fi nối sau khi dịch vụ đã chạy). Trả danh sách đã trỏ, gồm cả cũ."""
    from dns_proxy import adapter_config

    result = list(covered)
    for adapter in adapter_config.get_active_adapters():
        if adapter not in result and adapter_config.set_dns_to_localhost(adapter):
            result.append(adapter)
    return result


def restore_dns_all(adapters: List[str]) -> None:
    from dns_proxy import adapter_config

    for adapter in adapters:
        adapter_config.restore_dns_to_dhcp(adapter)


# ==============================================================================
