#!/usr/bin/env python3
"""给 MicroPython v1.29.0 源码打 IPv6 + SLAAC 补丁。
在 GitHub Actions 里由 build.yml 调用；也可本地手动跑。
用法: python3 patch.py <micropython源码根目录>
"""
import sys
import os

ROOT = sys.argv[1] if len(sys.argv) > 1 else "micropython"

# ---------- 补丁 1：sdkconfig.base 开启 IPv6 ----------
sdk_path = os.path.join(ROOT, "ports/esp32/boards/sdkconfig.base")
with open(sdk_path, "r", encoding="utf-8") as f:
    sdk = f.read()

if "CONFIG_LWIP_IPV6_AUTOCONFIG=y" not in sdk:
    ipv6_block = """

# ------- IPv6 + SLAAC patch (ESP32-S3 global IPv6) -------
CONFIG_LWIP_IPV6=y
CONFIG_LWIP_IPV6_AUTOCONFIG=y
CONFIG_LWIP_IPV6_DHCP6=n
CONFIG_LWIP_IPV6_RDNSS_MAX_DNS_SERVERS=2
CONFIG_LWIP_ND6=y
CONFIG_LWIP_IPV6_MLD=y
CONFIG_LWIP_DNS_MAX_SERVERS=6
# -------------------------------------------------------
"""
    sdk = sdk.rstrip() + "\n" + ipv6_block
    with open(sdk_path, "w", encoding="utf-8") as f:
        f.write(sdk)
    print("OK: sdkconfig.base patched (IPv6 + SLAAC enabled)")
else:
    print("SKIP: sdkconfig.base already patched")

# ---------- 补丁 2：network_wlan.c 创建 IPv6 link-local ----------
wlan_path = os.path.join(ROOT, "ports/esp32/network_wlan.c")
with open(wlan_path, "r", encoding="utf-8") as f:
    wlan = f.read()

sta_old = "        wlan_sta_obj.netif = esp_netif_create_default_wifi_sta();\n        wlan_sta_obj.active = false;"
sta_new = (
    "        wlan_sta_obj.netif = esp_netif_create_default_wifi_sta();\n"
    "#if CONFIG_LWIP_IPV6\n"
    "        // IPv6 patch: link-local address is required before SLAAC assigns a global address\n"
    "        esp_netif_create_ip6_linklocal(wlan_sta_obj.netif);\n"
    "#endif\n"
    "        wlan_sta_obj.active = false;"
)
ap_old = "        wlan_ap_obj.netif = esp_netif_create_default_wifi_ap();\n        wlan_ap_obj.active = false;"
ap_new = (
    "        wlan_ap_obj.netif = esp_netif_create_default_wifi_ap();\n"
    "#if CONFIG_LWIP_IPV6\n"
    "        esp_netif_create_ip6_linklocal(wlan_ap_obj.netif);\n"
    "#endif\n"
    "        wlan_ap_obj.active = false;"
)

changed = False
if sta_old in wlan and "esp_netif_create_ip6_linklocal(wlan_sta_obj.netif)" not in wlan:
    wlan = wlan.replace(sta_old, sta_new, 1)
    changed = True
    print("OK: STA netif patched")
if ap_old in wlan and "esp_netif_create_ip6_linklocal(wlan_ap_obj.netif)" not in wlan:
    wlan = wlan.replace(ap_old, ap_new, 1)
    changed = True
    print("OK: AP netif patched")

if changed:
    with open(wlan_path, "w", encoding="utf-8") as f:
        f.write(wlan)
elif "esp_netif_create_ip6_linklocal" not in wlan:
    raise SystemExit("PATCH FAILED: target code not found in network_wlan.c")
else:
    print("SKIP: network_wlan.c already patched")

print("\n=== Patched config ===")
with open(sdk_path, "r", encoding="utf-8") as f:
    for line in f:
        if "LWIP_IPV6" in line or "LWIP_ND6" in line:
            print(line.rstrip())
