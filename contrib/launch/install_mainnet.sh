#!/bin/bash
# HempCoin MAINNET node installer for Ubuntu 24.04. Runs beside a Seedling testnet node on the same server
# (own folder /home/thc/.hempcoin-main, own service hempcoind-main, ports 36777/36778, command 'thcm').
#   curl -fsSL https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/mainnet/contrib/launch/install_mainnet.sh | sudo TAG=mainnet-build-25 bash -s -- seed
# No keys are needed or asked for. Staking from a vault is started by the owner himself (startvaultstaking).
# Roles: seed (node that stakes), explorer (node + explorer + faucet + HTTPS), node (plain node).
# Env: TAG (required), DOMAIN (mainnet explorer HTTPS name, required for the explorer role), EXTRA_DOMAINS (more names, space separated), EMAIL (certbot).
set -euo pipefail
ROLE="${1:-seed}"
REPO="hempcoin-THC-project/hempcoin"
BRANCH="${BRANCH:-claude/mainnet}"
TAG="${TAG:?set TAG to the published mainnet release, for example mainnet-build-25}"
RAW="https://raw.githubusercontent.com/$REPO/$BRANCH"
BIN_URL="https://github.com/$REPO/releases/download/$TAG/HempCoin-mainnet-linux64.tar.gz"
SEEDS="seed1.hempcoin.org seed2.hempcoin.org seed3.hempcoin.org"
P2P=36777; RPC=36778
DOMAIN="${DOMAIN:-}"
EMAIL="${EMAIL:-admin@hempcoin.org}"
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
case "$ROLE" in seed|explorer|node) ;; *) echo "role must be seed, explorer or node"; exit 1;; esac
export DEBIAN_FRONTEND=noninteractive
echo "== HempCoin mainnet: role $ROLE"
[ "$ROLE" != explorer ] || [ -n "$DOMAIN" ] || { echo "set DOMAIN for the mainnet explorer (explorer.hempcoin.org serves the testnet today)"; exit 1; }

apt-get update -q
apt-get install -y -q curl ca-certificates ufw libevent-2.1-7t64 libevent-core-2.1-7t64 libevent-extra-2.1-7t64 libevent-pthreads-2.1-7t64 libsqlite3-0 libgmp10 libzmq5 libboost-filesystem1.83.0 libboost-program-options1.83.0 libboost-thread1.83.0 >/dev/null || true
id thc >/dev/null 2>&1 || useradd -m -s /bin/bash thc

# 1. Program, checked against the published checksum
TMP=$(mktemp -d); cd "$TMP"
if [ -n "${BIN_TAR:-}" ]; then
  # Pre-release bootstrap: a tarball already on this machine, checked against BIN_SHA256.
  cp "$BIN_TAR" node.tar.gz
  echo "${BIN_SHA256:?set BIN_SHA256}  node.tar.gz" | sha256sum -c -
else
  curl -fsSL -o node.tar.gz "$BIN_URL"
  curl -fsSL -o SHA256SUMS.txt "https://github.com/$REPO/releases/download/$TAG/SHA256SUMS.txt"
  grep " HempCoin-mainnet-linux64.tar.gz" SHA256SUMS.txt | sed 's/HempCoin-mainnet-linux64.tar.gz/node.tar.gz/' | sha256sum -c -
fi
tar xzf node.tar.gz
if ldd HempCoin-mainnet-linux64/hempcoind | grep -q "not found"; then echo "!! missing libraries:"; ldd HempCoin-mainnet-linux64/hempcoind | grep "not found"; fi
# Own file names, so the testnet node's program is never replaced.
install -m 755 HempCoin-mainnet-linux64/hempcoind /usr/local/bin/hempcoind-main
install -m 755 HempCoin-mainnet-linux64/hempcoin-cli /usr/local/bin/hempcoin-cli-main
cd /; rm -rf "$TMP"

# 2. Config (made up RPC password, local only)
D=/home/thc/.hempcoin-main
CONF=$D/hempcoin.conf
mkdir -p $D
if [ ! -f "$CONF" ]; then
  PW=$(head -c 24 /dev/urandom | base64 | tr -dc A-Za-z0-9)
  {
    echo "server=1"; echo "daemon=0"; echo "txindex=1"
    echo "[main]"
    echo "rpcuser=thc"; echo "rpcpassword=$PW"; echo "rpcbind=127.0.0.1"; echo "rpcallowip=127.0.0.1"
    echo "listen=1"; echo "dbcache=100"; echo "maxconnections=48"; echo "maxmempool=100"
    echo "staking=0"; echo "rescuemine=$([ "$ROLE" = seed ] && echo 1 || echo 0)"
    for ip in $SEEDS; do echo "addnode=$ip:$P2P"; done
  } > "$CONF"
fi
chown -R thc:thc $D; chmod 600 "$CONF"

cat > /etc/systemd/system/hempcoind-main.service <<UNIT
[Unit]
Description=HempCoin mainnet node
After=network-online.target
Wants=network-online.target
[Service]
User=thc
ExecStart=/usr/local/bin/hempcoind-main -conf=$CONF -datadir=$D
Restart=always
RestartSec=10
TimeoutStopSec=120
[Install]
WantedBy=multi-user.target
UNIT
cat > /usr/local/bin/thcm <<'CLI'
#!/bin/bash
exec sudo -u thc /usr/local/bin/hempcoin-cli-main -conf=/home/thc/.hempcoin-main/hempcoin.conf -datadir=/home/thc/.hempcoin-main "$@"
CLI
chmod 755 /usr/local/bin/thcm
ufw allow $P2P/tcp >/dev/null
systemctl daemon-reload; systemctl enable --now hempcoind-main
echo "== mainnet node running. Try: thcm getblockchaininfo"

# 3. Explorer, faucet and HTTPS
if [ "$ROLE" = explorer ]; then
  apt-get install -y -q python3 nginx certbot python3-certbot-nginx git >/dev/null
  rm -rf /home/thc/explorer-main
  git clone -q --depth 1 -b "$BRANCH" "https://github.com/$REPO.git" /tmp/thcsrc
  cp -r /tmp/thcsrc/explorer /home/thc/explorer-main; rm -rf /tmp/thcsrc
  chown -R thc:thc /home/thc/explorer-main
  PW=$(grep rpcpassword "$CONF" | cut -d= -f2)
  RPCURL="http://thc:$PW@127.0.0.1:$RPC"
  for svc in indexer web; do
    if [ $svc = indexer ]; then CMD="/usr/bin/python3 indexer.py --network main --db thc.db --rpc $RPCURL"
    else CMD="/usr/bin/python3 server.py --network main --db thc.db --rpc $RPCURL --host 127.0.0.1 --port 8090"; fi
    cat > /etc/systemd/system/thcm-$svc.service <<UNIT
[Unit]
Description=HempCoin mainnet explorer $svc
After=hempcoind-main.service
[Service]
User=thc
WorkingDirectory=/home/thc/explorer-main
ExecStart=$CMD
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
    chmod 600 /etc/systemd/system/thcm-$svc.service   # it holds the local RPC password
  done
  NAMES="$DOMAIN ${EXTRA_DOMAINS:-}"
  cat > /etc/nginx/sites-available/explorer-main <<NGX
limit_req_zone \$binary_remote_addr zone=apimain:10m rate=10r/s;
server {
  listen 80;
  server_name $NAMES;
  location / {
    limit_req zone=apimain burst=40 nodelay;
    proxy_pass http://127.0.0.1:8090;
    proxy_set_header Host \$host;
    proxy_set_header X-Real-IP \$remote_addr;
  }
}
NGX
  ln -sf /etc/nginx/sites-available/explorer-main /etc/nginx/sites-enabled/explorer-main
  nginx -t && systemctl reload nginx
  until thcm getblockchaininfo >/dev/null 2>&1; do sleep 2; done
  systemctl daemon-reload; systemctl enable --now thcm-indexer thcm-web
  CERTARGS=""; for n in $NAMES; do CERTARGS="$CERTARGS -d $n"; done
  certbot --nginx --non-interactive --agree-tos -m "$EMAIL" --redirect $CERTARGS \
    || echo "!! HTTPS not set yet (DNS may not point here yet). Rerun later: certbot --nginx$CERTARGS"
  echo "== explorer at https://$DOMAIN"
fi
echo "== done"
