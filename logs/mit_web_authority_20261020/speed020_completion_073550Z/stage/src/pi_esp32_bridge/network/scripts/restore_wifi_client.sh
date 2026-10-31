#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run with sudo: sudo $0" >&2
    exit 1
fi

echo "Stopping AP services and restoring Netplan Wi-Fi client mode."
systemctl stop hostapd.service dnsmasq.service 2>/dev/null || true

if [[ -f /run/systemd/network/00-tote-robot-ap.network ]]; then
    rm -f /run/systemd/network/00-tote-robot-ap.network
fi
networkctl reload

# Netplan regenerates the original networkd and wpa_supplicant runtime files
# from the existing /etc/netplan configuration. eth0's files are not edited.
netplan generate
netplan apply

if systemctl list-unit-files netplan-wpa-wlan0.service --no-legend \
    | grep -q netplan-wpa-wlan0.service; then
    systemctl restart netplan-wpa-wlan0.service
fi
networkctl reconfigure wlan0 2>/dev/null || true

echo "Wi-Fi client mode restore requested. Current state:"
ip -brief address show dev wlan0
ip route
