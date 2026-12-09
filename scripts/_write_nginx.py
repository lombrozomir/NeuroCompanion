from pathlib import Path

deploy = Path(__file__).resolve().parents[1] / "deploy"
deploy.mkdir(parents=True, exist_ok=True)

(deploy / "nginx-neurolocal.conf").write_text(
    """server {
    listen 8787 default_server;
    listen [::]:8787 default_server;
    server_name _;

    root /var/www/neurolocal;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:18765;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header Authorization $http_authorization;
        proxy_read_timeout 120s;
        proxy_connect_timeout 5s;
    }
}
""",
    encoding="utf-8",
    newline="\n",
)

(deploy / "setup-vps.sh").write_text(
    """#!/usr/bin/env bash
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
""",
    encoding="utf-8",
    newline="\n",
)

print("wrote", deploy / "nginx-neurolocal.conf")
print((deploy / "nginx-neurolocal.conf").read_text())
