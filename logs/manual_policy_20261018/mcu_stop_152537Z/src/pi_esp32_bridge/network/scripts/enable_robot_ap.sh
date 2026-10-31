#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run with sudo: sudo $0" >&2
    exit 1
fi

for command_name in hostapd dnsmasq networkctl ip; do
    if ! command -v "${command_name}" >/dev/null; then
        echo "Missing ${command_name}; run prepare_robot_ap.sh first." >&2
        exit 1
    fi
done

if [[ ! -e /sys/class/net/wlan0 ]]; then
    echo "wlan0 does not exist; refusing to alter networking." >&2
    exit 1
fi
if [[ ! -f /etc/hostapd/hostapd.conf \
   || ! -f /etc/dnsmasq.d/tote-robot-ap.conf \
   || ! -f /usr/local/share/tote-robot-ap/00-tote-robot-ap.network ]]; then
    echo "Installed AP configuration is incomplete; run prepare_robot_ap.sh." >&2
    exit 1
fi

echo "Switching wlan0 from Wi-Fi client mode to TOTE_ROBOT AP mode."
echo "eth0 is not modified and remains the maintenance connection."
systemctl stop netplan-wpa-wlan0.service 2>/dev/null || true
systemctl stop wpa_supplicant.service 2>/dev/null || true

install -m 0644 /usr/local/share/tote-robot-ap/00-tote-robot-ap.network \
    /run/systemd/network/00-tote-robot-ap.network
networkctl reload
networkctl reconfigure wlan0
ip link set wlan0 up

systemctl restart hostapd.service
systemctl restart dnsmasq.service

if ! ip -4 address show dev wlan0 | grep -q '192\.168\.50\.1/24'; then
    echo "AP services started, but wlan0 lacks 192.168.50.1/24." >&2
    echo "Run restore-tote-wifi-client, then inspect service logs." >&2
    exit 1
fi

echo "TOTE_ROBOT is active at 192.168.50.1."
echo "Password: 12345678"
