#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run with sudo: sudo $0" >&2
    exit 1
fi

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source_dir=$(cd -- "${script_dir}/.." && pwd)
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
backup_dir="/var/backups/tote-robot-ap/${timestamp}"

echo "Backing up existing network configuration to ${backup_dir}"
install -d -m 0700 "${backup_dir}"
for path in /etc/netplan /etc/wpa_supplicant /etc/hostapd \
    /etc/default/hostapd /etc/dnsmasq.conf /etc/dnsmasq.d; do
    if [[ -e ${path} ]]; then
        cp -a --parents "${path}" "${backup_dir}"
    fi
done

echo "Installing AP packages while Wi-Fi client mode is still active"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y hostapd dnsmasq

# Package installation may start dnsmasq. Keep AP components inactive until the
# explicit enable script is run after Codex has exited.
systemctl stop hostapd.service dnsmasq.service 2>/dev/null || true
systemctl disable hostapd.service dnsmasq.service 2>/dev/null || true
systemctl unmask hostapd.service

install -d -m 0755 /etc/hostapd /etc/dnsmasq.d
install -m 0600 "${source_dir}/config/hostapd.conf" /etc/hostapd/hostapd.conf
install -m 0644 "${source_dir}/config/dnsmasq-tote-robot-ap.conf" \
    /etc/dnsmasq.d/tote-robot-ap.conf

if [[ -f /etc/default/hostapd ]]; then
    if grep -q '^DAEMON_CONF=' /etc/default/hostapd; then
        sed -i 's|^DAEMON_CONF=.*|DAEMON_CONF="/etc/hostapd/hostapd.conf"|' \
            /etc/default/hostapd
    else
        echo 'DAEMON_CONF="/etc/hostapd/hostapd.conf"' >> /etc/default/hostapd
    fi
fi

install -d -m 0755 /usr/local/share/tote-robot-ap
install -m 0644 "${source_dir}/config/00-tote-robot-ap.network" \
    /usr/local/share/tote-robot-ap/00-tote-robot-ap.network
install -m 0755 "${source_dir}/scripts/enable_robot_ap.sh" \
    /usr/local/sbin/enable-tote-robot-ap
install -m 0755 "${source_dir}/scripts/restore_wifi_client.sh" \
    /usr/local/sbin/restore-tote-wifi-client
install -m 0644 "${source_dir}/systemd/tote-robot-ap.service" \
    /etc/systemd/system/tote-robot-ap.service
systemctl daemon-reload
systemctl disable tote-robot-ap.service 2>/dev/null || true

dnsmasq --test
echo "AP files installed but NOT activated. Backup: ${backup_dir}"
echo "Exit Codex before running enable-tote-robot-ap."
