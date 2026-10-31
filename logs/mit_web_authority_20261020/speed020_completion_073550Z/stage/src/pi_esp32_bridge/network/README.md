# TOTE_ROBOT access point

These files prepare a local 2.4 GHz WPA2 access point on wlan0:

- SSID: TOTE_ROBOT
- WPA2 password: 12345678
- Pi address: 192.168.50.1/24
- DHCP pool: 192.168.50.100 through 192.168.50.200

The scripts do not bridge or modify eth0. Internet forwarding/NAT is intentionally
not configured. The existing Netplan client configuration remains the source used
to restore wlan0. Avahi remains available for tote-pi.local when the laptop supports
mDNS.

## Safety and preparation

Do not activate the AP during an Internet-dependent Codex session. While wlan0 is
still connected as a client, install and validate the files:

    cd ~/robot_ws/src/pi_esp32_bridge
    sudo ./network/scripts/prepare_robot_ap.sh

The preparation script backs up /etc/netplan and related Wi-Fi files below
/var/backups/tote-robot-ap, installs hostapd and dnsmasq, installs these
configurations, validates them, and leaves AP services and auto-start disabled.

After exiting Codex, activate the AP manually:

    sudo /usr/local/sbin/enable-tote-robot-ap

Restore the prior Wi-Fi client mode from the eth0 maintenance connection if needed:

    sudo /usr/local/sbin/restore-tote-wifi-client

## Verification

On the Pi:

    ip -4 -brief address show wlan0
    systemctl --no-pager --full status hostapd dnsmasq
    journalctl -u hostapd -u dnsmasq --no-pager -n 100
    cat /var/lib/misc/dnsmasq.leases
    ping -c 3 192.168.50.100

On Windows PowerShell after connecting to TOTE_ROBOT:

    ipconfig
    ping 192.168.50.1
    ssh nhomtote@192.168.50.1

The assigned Wi-Fi address should be in 192.168.50.100-200. The ping from the Pi
must use the laptop's actual assigned address if it is not 192.168.50.100.

## ROS 2 discovery over Wi-Fi

Use the same ROS_DOMAIN_ID on both systems and allow ROS 2/DDS through the Windows
Private-network firewall. Do not set an Ethernet-only peer address or discovery
server. Default DDS multicast is appropriate for this direct AP network.

On both the Pi and laptop terminals:

    export ROS_DOMAIN_ID=50
    export ROS_LOCALHOST_ONLY=0

In Windows PowerShell use:

    $env:ROS_DOMAIN_ID="50"
    $env:ROS_LOCALHOST_ONLY="0"

Then run a Pi node and verify from the laptop:

    ros2 topic list
    ros2 node list

If discovery is blocked, first confirm the Windows network profile is Private and
that the selected ROS 2 RMW implementation is the same or interoperable on both
machines. The hostapd configuration does not enable client isolation.

## Optional automatic startup

Only after manual AP testing succeeds:

    sudo systemctl enable tote-robot-ap.service
    sudo systemctl start tote-robot-ap.service

To disable auto-start and return to client mode:

    sudo systemctl disable --now tote-robot-ap.service
    sudo /usr/local/sbin/restore-tote-wifi-client

No reboot is performed by any script.
