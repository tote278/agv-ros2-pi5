# TOTET AGV - Mobile API Boot Fix

## Su co
Sau boot, ROS Mapping hoat dong nhung:
- ros_ready=false
- Command authority publisher missing/duplicate
- Mapping preflight FAIL

## Bang chung lich su
Ngay 19/10/2026:
- Mobile API khoi tao DDS khi tailscale0 chua san sang.
- HTTP van chay nhung ROS publisher khong tao duoc.
- Restart rieng agv-mobile-api.service sau khi
  Tailscale san sang da khoi phuc dieu khien.

## Khac phuc
Systemd cho tailscale0 co IPv4 truoc khi start API.

File:
- tools/wait_tailscale0_for_api.sh
- /etc/systemd/system/agv-mobile-api.service.d/20-wait-tailscale.conf

Khong restart Mapping, MUX, Bridge.
Khong tu ARM hoac gui lenh chuyen dong.

## Kiem tra
curl -s http://127.0.0.1:8765/api/v1/health
bash tools/mapping_preflight.sh

## Neu van ros_ready=false
Kiem tra journal va interface DDS truoc khi restart.
Khong restart lap lai.

## Rollback
sudo rm /etc/systemd/system/agv-mobile-api.service.d/20-wait-tailscale.conf
sudo systemctl daemon-reload

## Gioi han
Chi khac phuc race tailscale0 luc boot.
Khong sua loi MIT V3.4.5 mat lease khi lai.
