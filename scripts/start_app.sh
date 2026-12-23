#!/usr/bin/env bash
# (Re)starts the app, with Caddy in front of it to provide HTTPS. Run as root.
set -euo pipefail

# sslip.io turns an IP address into a free host name, which HTTPS needs
token=$(curl -sfX PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
ip=$(curl -sf http://169.254.169.254/latest/meta-data/public-ipv4 -H "X-aws-ec2-metadata-token: $token")
site="${ip//./-}.sslip.io"

docker network create web >/dev/null 2>&1 || true
docker rm -f patch-oracle caddy >/dev/null 2>&1 || true
# Only Caddy can reach the app, so the app can trust the visitor address Caddy passes on
docker run -d --name patch-oracle --network web --restart unless-stopped \
  --env-file /etc/patch-oracle.env -e FORWARDED_ALLOW_IPS='*' patch-oracle
docker run -d --name caddy --network web --restart unless-stopped \
  -p 80:80 -p 443:443 -v caddy_data:/data \
  caddy:2 caddy reverse-proxy --from "$site" --to patch-oracle:8000
echo "https://$site"
