#!/usr/bin/env bash
# Put Patch Oracle on an AWS EC2 server (Ubuntu).
# Usage: ./scripts/deploy_aws.sh <server-ip> <path-to-key.pem>
set -euo pipefail
cd "$(dirname "$0")/.."

HOST="ubuntu@${1:?server IP missing}"
KEY="${2:?key file missing}"
SSH=(ssh -i "$KEY" -o StrictHostKeyChecking=accept-new)

[ -f .env ] || { echo "No .env file here"; exit 1; }
[ -d chroma_db_v2 ] || { echo "No database yet. Run: python -m patch_oracle.pipeline"; exit 1; }

echo "1/3 Installing Docker on the server (first time only)..."
"${SSH[@]}" "$HOST" 'command -v docker >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq docker.io)
  mkdir -p ~/patch-oracle'

echo "2/3 Copying the app..."
tar czf - Dockerfile .dockerignore requirements.txt patch_oracle chroma_db_v2 \
  | "${SSH[@]}" "$HOST" 'tar xzf - -C ~/patch-oracle'
"${SSH[@]}" "$HOST" 'umask 077; cat > ~/patch-oracle.env' < .env

echo "3/3 Building and starting..."
"${SSH[@]}" "$HOST" 'cd ~/patch-oracle && sudo docker build -t patch-oracle . \
  && (sudo docker rm -f patch-oracle 2>/dev/null || true) \
  && sudo docker run -d --name patch-oracle --restart unless-stopped \
       --env-file ~/patch-oracle.env -p 80:8000 patch-oracle'

echo "Done. Open http://$1 in about 30 seconds."
