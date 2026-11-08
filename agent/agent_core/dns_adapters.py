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


def restore_dns_all(adapters: List[str]) -> None:
    from dns_proxy import adapter_config

    for adapter in adapters:
        adapter_config.restore_dns_to_dhcp(adapter)


# ==============================================================================
