#!/usr/bin/env bash
set -euo pipefail

echo "[TOTET] Waiting for Tailscale IPv4..."

for ((i=0; i<90; i++)); do
    if ip -4 -o addr show dev tailscale0 2>/dev/null | grep -q ' inet '; then
        echo "[TOTET] tailscale0 READY"
        exit 0
    fi
    sleep 1
done

echo "[TOTET] ERROR: tailscale0 unavailable" >&2
exit 1
