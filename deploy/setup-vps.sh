#!/usr/bin/env bash
set -euo pipefail
apt-get update -y
apt-get install -y nginx autossh
mkdir -p /var/www/neurolocal
rsync -a --delete /opt/neurolocal/web/ /var/www/neurolocal/
install -m 0644 /opt/neurolocal/deploy/nginx-neurolocal.conf /etc/nginx/sites-available/neurolocal
ln -sfn /etc/nginx/sites-available/neurolocal /etc/nginx/sites-enabled/neurolocal
rm -f /etc/nginx/sites-enabled/default
if ! grep -q '^GatewayPorts clientspecified' /etc/ssh/sshd_config 2>/dev/null; then
  echo 'GatewayPorts clientspecified' >> /etc/ssh/sshd_config
  systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
fi
if command -v ufw >/dev/null 2>&1; then
  ufw allow 8787/tcp || true
fi
nginx -t
systemctl enable nginx
systemctl restart nginx
echo OK: companion web on :8787
