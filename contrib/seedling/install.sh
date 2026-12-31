#!/bin/bash
# HempCoin Seedling testnet installer for Ubuntu 24.04.
#   curl -fsSL https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling/install.sh | sudo bash -s -- seed
# Roles: seed (node that stakes), explorer (node + explorer + faucet + HTTPS), node (plain node).
# Env: DOMAIN (explorer HTTPS name, default explorer.hempcoin.org), EXTRA_DOMAINS (more names, space separated), EMAIL (certbot).
set -euo pipefail
ROLE="${1:-seed}"
REPO="hempcoin-THC-project/hempcoin"
BRANCH="${BRANCH:-claude/seedling}"
TAG="${TAG:-seedling-build-24}"   # pinned: once the mainnet release is out, "latest" is the mainnet build
RAW="https://raw.githubusercontent.com/$REPO/$BRANCH"
BIN_URL="https://github.com/$REPO/releases/download/$TAG/HempCoin-linux64.tar.gz"
SEEDS="138.197.114.188 134.209.82.74 167.71.194.168 104.236.11.248"
P2P=36877; RPC=36878
DOMAIN="${DOMAIN:-explorer.hempcoin.org}"
EMAIL="${EMAIL:-admin@hempcoin.org}"
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
case "$ROLE" in seed|explorer|node) ;; *) echo "role must be seed, explorer or node"; exit 1;; esac
export DEBIAN_FRONTEND=noninteractive
echo "== HempCoin Seedling: role $ROLE"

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
  grep " HempCoin-linux64.tar.gz" SHA256SUMS.txt | sed 's/HempCoin-linux64.tar.gz/node.tar.gz/' | sha256sum -c -
fi
tar xzf node.tar.gz
if ldd HempCoin-linux64/hempcoind | grep -q "not found"; then echo "!! missing libraries:"; ldd HempCoin-linux64/hempcoind | grep "not found"; fi
install -m 755 HempCoin-linux64/hempcoind HempCoin-linux64/hempcoin-cli /usr/local/bin/
cd /; rm -rf "$TMP"

# 2. Config (made up RPC password, local only)
CONF=/home/thc/.hempcoin/hempcoin.conf
mkdir -p /home/thc/.hempcoin
if [ ! -f "$CONF" ]; then
  PW=$(head -c 24 /dev/urandom | base64 | tr -dc A-Za-z0-9)
  {
    echo "testnet=1"; echo "server=1"; echo "daemon=0"; echo "txindex=1"
    echo "[test]"
    echo "rpcuser=thc"; echo "rpcpassword=$PW"; echo "rpcbind=127.0.0.1"; echo "rpcallowip=127.0.0.1"
    echo "listen=1"; echo "dbcache=100"; echo "maxconnections=48"; echo "maxmempool=100"
    echo "staking=$([ "$ROLE" = seed ] && echo 1 || echo 0)"
    for ip in $SEEDS; do echo "addnode=$ip:$P2P"; done
  } > "$CONF"
fi
chown -R thc:thc /home/thc/.hempcoin; chmod 600 "$CONF"

cat > /etc/systemd/system/hempcoind.service <<UNIT
[Unit]
Description=HempCoin Seedling node
After=network-online.target
Wants=network-online.target
[Service]
User=thc
ExecStart=/usr/local/bin/hempcoind -conf=$CONF -datadir=/home/thc/.hempcoin
Restart=always
RestartSec=10
TimeoutStopSec=120
[Install]
WantedBy=multi-user.target
UNIT
cat > /usr/local/bin/thc <<'CLI'
#!/bin/bash
exec sudo -u thc /usr/local/bin/hempcoin-cli -conf=/home/thc/.hempcoin/hempcoin.conf -datadir=/home/thc/.hempcoin "$@"
CLI
chmod 755 /usr/local/bin/thc
ufw allow $P2P/tcp >/dev/null
systemctl daemon-reload; systemctl enable --now hempcoind
echo "== node running. Try: thc getblockchaininfo"

# 3. Explorer, faucet and HTTPS
if [ "$ROLE" = explorer ]; then
  apt-get install -y -q python3 nginx certbot python3-certbot-nginx git >/dev/null
  rm -rf /home/thc/explorer
  git clone -q --depth 1 -b "$BRANCH" "https://github.com/$REPO.git" /tmp/thcsrc
  cp -r /tmp/thcsrc/explorer /home/thc/explorer; rm -rf /tmp/thcsrc
  chown -R thc:thc /home/thc/explorer
  PW=$(grep rpcpassword "$CONF" | cut -d= -f2)
  RPCURL="http://thc:$PW@127.0.0.1:$RPC"
  for svc in indexer web; do
    if [ $svc = indexer ]; then CMD="/usr/bin/python3 indexer.py --network test --db thc.db --rpc $RPCURL"
    else CMD="/usr/bin/python3 server.py --network test --db thc.db --rpc $RPCURL --host 127.0.0.1 --port 8080 --faucet-wallet faucet --genesis none"; fi
    cat > /etc/systemd/system/thc-$svc.service <<UNIT
[Unit]
Description=HempCoin explorer $svc
After=hempcoind.service
[Service]
User=thc
WorkingDirectory=/home/thc/explorer
ExecStart=$CMD
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
UNIT
    chmod 600 /etc/systemd/system/thc-$svc.service   # it holds the local RPC password
  done
  NAMES="$DOMAIN ${EXTRA_DOMAINS:-}"
  cat > /etc/nginx/sites-available/explorer <<NGX
limit_req_zone \$binary_remote_addr zone=api:10m rate=10r/s;
server {
  listen 80;
  server_name $NAMES;
  location / {
    limit_req zone=api burst=40 nodelay;
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host \$host;
    proxy_set_header X-Real-IP \$remote_addr;
  }
}
NGX
  ln -sf /etc/nginx/sites-available/explorer /etc/nginx/sites-enabled/explorer
  rm -f /etc/nginx/sites-enabled/default
  nginx -t && systemctl reload nginx
  until thc getblockchaininfo >/dev/null 2>&1; do sleep 2; done
  if ! thc listwallets | grep -q '"faucet"'; then
    thc loadwallet faucet >/dev/null 2>&1 || thc createwallet faucet >/dev/null
  fi
  grep -q '^wallet=faucet' "$CONF" || sed -i "/^\[test\]/a wallet=faucet" "$CONF"
  [ -f /home/thc/.hempcoin/faucetaddress ] || thc -rpcwallet=faucet getnewvaultaddress faucet > /home/thc/.hempcoin/faucetaddress
  echo "== faucet address (fund it at launch): $(cat /home/thc/.hempcoin/faucetaddress)"
  systemctl daemon-reload; systemctl enable --now thc-indexer thc-web
  CERTARGS=""; for n in $NAMES; do CERTARGS="$CERTARGS -d $n"; done
  certbot --nginx --non-interactive --agree-tos -m "$EMAIL" --redirect $CERTARGS \
    || echo "!! HTTPS not set yet (DNS may not point here yet). Rerun later: certbot --nginx$CERTARGS"
  echo "== explorer at https://$DOMAIN"
fi
echo "== done"
