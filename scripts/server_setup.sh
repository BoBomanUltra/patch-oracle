#!/usr/bin/env bash
# Runs once, as root, on a new Ubuntu server. Expects this repo at /opt/patch-oracle.
# Log: /var/log/patch-oracle-setup.log
set -euo pipefail
exec > >(tee -a /var/log/patch-oracle-setup.log) 2>&1
cd "$(dirname "$0")/.."

echo "1/5 Adding swap, so a small server does not run out of memory"
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "2/5 Installing Docker"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get install -y -qq docker.io

echo "3/5 Building the image and the database"
install -m 600 /dev/null /etc/patch-oracle.env
echo "ASKS_PER_DAY=100" > /etc/patch-oracle.env
mkdir -p chroma_db_v2 data
docker build -t patch-oracle .
chown -R 1000:1000 chroma_db_v2 data   # the app's user inside the container
docker run --rm -v "$PWD/chroma_db_v2:/app/chroma_db_v2" -v "$PWD/data:/app/data" \
  -v "$PWD/eval:/app/eval:ro" -v "$PWD/scripts:/app/scripts:ro" patch-oracle python -m scripts.build_db
docker build -t patch-oracle .   # again, now with the database inside

echo "4/5 Adding the start and set-key commands"
cat > /usr/local/bin/start-app <<'EOF'
#!/usr/bin/env bash
docker rm -f patch-oracle >/dev/null 2>&1 || true
docker run -d --name patch-oracle --restart unless-stopped --env-file /etc/patch-oracle.env -p 80:8000 patch-oracle
EOF
cat > /usr/local/bin/set-key <<'EOF'
#!/usr/bin/env bash
# Saves the Claude API key where only root can read it, then restarts the app.
[ "$(id -u)" = 0 ] || exec sudo "$0"
read -rsp "Paste your Claude API key (it stays hidden), then press Enter: " key; echo
key="${key//[[:space:]]/}"
case "$key" in sk-ant-*) ;; *) echo "That does not look like a Claude API key. Nothing changed."; exit 1 ;; esac
sed -i '/^ANTHROPIC_API_KEY=/d' /etc/patch-oracle.env
echo "ANTHROPIC_API_KEY=$key" >> /etc/patch-oracle.env
start-app >/dev/null && echo "Saved. The app restarts in about 30 seconds."
EOF
chmod 755 /usr/local/bin/start-app /usr/local/bin/set-key

echo "5/5 Starting the app"
start-app
echo "SETUP DONE"
