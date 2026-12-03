#!/usr/bin/env bash
# Bridge Lane Labs - server bootstrap
# Turns a fresh Ubuntu 24.04 VM (Oracle Cloud) into a standard BLL host:
# patched, auto-updating, Docker + compose, cloudflared, log rotation,
# and a timer that pulls new uat/prod images every minute.
# Run once as the default user:  sudo bash bootstrap.sh <hostname>
set -euo pipefail

HOST="${1:-bll-prod-01}"
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo"; exit 1; }

echo "==> Hostname: $HOST"
hostnamectl set-hostname "$HOST"
timedatectl set-timezone America/New_York

echo "==> System updates"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get upgrade -y
apt-get install -y ca-certificates curl gnupg unattended-upgrades fail2ban git
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> Reboot by itself at 4 AM when an update needs it"
# Containers have restart: unless-stopped, so sites come back on their own.
# On an existing server, run just this block (it doesn't touch Docker).
cat > /etc/apt/apt.conf.d/52bll-auto-reboot <<'APT'
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-WithUsers "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:00";
APT

echo "==> SSH: keys only"
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
systemctl reload ssh || systemctl reload sshd

echo "==> Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{ "log-driver": "json-file", "log-opts": { "max-size": "10m", "max-file": "3" } }
JSON
systemctl restart docker
usermod -aG docker "${SUDO_USER:-ubuntu}"

echo "==> cloudflared"
mkdir -p --mode=0755 /usr/share/keyrings
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' \
  > /etc/apt/sources.list.d/cloudflared.list
apt-get update -y && apt-get install -y cloudflared

echo "==> Update timer (every minute: pull new images, restart what changed)"
cat > /usr/local/bin/bll-update <<'SH'
#!/usr/bin/env bash
# For each /opt/bll/<folder>/ with a compose.prod.yaml and .env:
# pull the tagged image (uat or prod) and restart only if it changed.
set -u
exec 9>/run/bll-update.lock
flock -n 9 || exit 0
for dir in /opt/bll/*/; do
  [ -f "$dir/compose.prod.yaml" ] && [ -f "$dir/.env" ] || continue
  cd "$dir" || continue
  docker compose -f compose.prod.yaml pull -q     && docker compose -f compose.prod.yaml up -d --remove-orphans     || echo "bll-update: failed in $dir" >&2
done
docker image prune -f >/dev/null
SH
chmod 755 /usr/local/bin/bll-update
cat > /etc/systemd/system/bll-update.service <<'UNIT'
[Unit]
Description=Bridge Lane Labs: pull new images and restart changed projects
After=docker.service network-online.target
Requires=docker.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/bll-update
UNIT
cat > /etc/systemd/system/bll-update.timer <<'UNIT'
[Unit]
Description=Run bll-update every minute

[Timer]
OnBootSec=1min
OnUnitActiveSec=1min

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now bll-update.timer

echo "==> App folder"
mkdir -p /opt/bll && chown "${SUDO_USER:-ubuntu}": /opt/bll

echo
echo "Done. Log out and back in (so 'docker' works without sudo), then check:"
echo "  docker run --rm hello-world"
echo "  cloudflared --version"
