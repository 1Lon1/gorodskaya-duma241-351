#!/usr/bin/env bash
set -euo pipefail

case "$1" in
  app) listen_address=127.0.0.1 ;;
  db) listen_address=192.168.56.20 ;;
  *) echo 'Usage: configure-exporter.sh app|db' >&2; exit 2 ;;
esac

install -d /etc/systemd/system/prometheus-node-exporter.service.d
cat > /etc/systemd/system/prometheus-node-exporter.service.d/lab8.conf <<EOF
[Service]
ExecStart=
ExecStart=/usr/bin/prometheus-node-exporter --web.listen-address=${listen_address}:9100
EOF
if ! dpkg-query -W -f='${db:Status-Status}\n' prometheus-node-exporter 2>/dev/null | grep -qx installed; then
  apt-get install -y --no-install-recommends prometheus-node-exporter
fi
if [[ "$1" == db ]]; then
  ufw allow from 192.168.56.10 to 192.168.56.20 port 9100 proto tcp
fi
systemctl daemon-reload
systemctl enable prometheus-node-exporter
systemctl restart prometheus-node-exporter
systemctl is-active prometheus-node-exporter
