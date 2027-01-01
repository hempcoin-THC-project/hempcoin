#!/bin/bash
# Upgrade a Seedling testnet server to build 25 (Jan 1, 2027).
#   bash upgrade_b25.sh check     -> changes nothing, prints the current state
#   bash upgrade_b25.sh upgrade   -> backups, then installs build 25 and restarts the node
#   bash upgrade_b25.sh rollback  -> puts the previous programs back and restarts the node
# Free backups only (Tim, Dec 29): old programs, every wallet (backupwallet), the settings file. Chain data is not
# copied; a server can download it again from the others.
set -u
MODE="${1:-check}"
URL="https://github.com/hempcoin-THC-project/hempcoin/releases/download/seedling-build-25/HempCoin-linux64.tar.gz"
SHA="e1d9197f72b8274a81b7ddc00fbaeab7316667e5dc916469f5cfe4bb3b6923f1"
CONF=/home/thc/.hempcoin/hempcoin.conf
DATA=/home/thc/.hempcoin
BIN=/usr/local/bin
BK=/root/backup-pre-b25-20270101
CLI() { sudo -u thc "$BIN/hempcoin-cli" -conf=$CONF -datadir=$DATA "$@"; }
say() { echo "== $*"; }

UNIT=$(grep -l "hempcoind" /etc/systemd/system/*.service 2>/dev/null | head -1 | xargs -r basename)

state() {
  say "host $(hostname)  unit ${UNIT:-NONE}  $(systemctl is-active "${UNIT:-x}" 2>/dev/null)"
  say "version $($BIN/hempcoind -version 2>/dev/null | head -1)"
  say "height $(CLI getblockcount 2>&1)  best $(CLI getbestblockhash 2>&1 | cut -c1-16)"
  say "peers $(CLI getconnectioncount 2>&1)  subversion $(CLI getnetworkinfo 2>/dev/null | grep -o '"subversion": "[^"]*"')"
  say "wallets $(CLI listwallets 2>/dev/null | tr -d '\n ')"
  say "staking $(CLI getvaultstakinginfo 2>/dev/null | grep -E '"(running|coins|blocks_staked)"' | tr -d '\n ')"
  say "disk free $(df -h / | awk 'NR==2{print $4}')"
}

case "$MODE" in
check)
  state ;;
upgrade)
  [ -n "$UNIT" ] || { say "STOP: no systemd unit runs hempcoind; nothing changed"; exit 1; }
  state
  say "1/5 backups into $BK"
  mkdir -p "$BK" && chmod 700 "$BK"
  cp -p $BIN/hempcoind "$BK/hempcoind.prev" && cp -p $BIN/hempcoin-cli "$BK/hempcoin-cli.prev" || { say "STOP: could not copy programs"; exit 1; }
  cp -p $CONF "$BK/"
  find $DATA -maxdepth 3 \( -name "vault*" -o -name settings.json \) -type f -exec cp -p --parents {} "$BK/" \; 2>/dev/null
  WB=/home/thc/wallet-backup-pre-b25-20270101; mkdir -p $WB && chown thc:thc $WB && chmod 700 $WB
  for w in $(CLI listwallets 2>/dev/null | grep -o '"[^"]*"' | tr -d '"'); do
    n=${w:-default}; n=${n//\//_}
    CLI -rpcwallet="$w" backupwallet "$WB/$n.dat" && say "   wallet '$w' backed up" || { say "STOP: wallet '$w' backup failed; nothing installed"; exit 1; }
  done
  cp -rp $WB "$BK/" ; ls -la "$BK" "$BK/$(basename $WB)"
  say "2/5 download build 25 and check its fingerprint"
  T=$(mktemp -d); curl -fsSL "$URL" -o $T/p.tgz || { say "STOP: download failed"; exit 1; }
  echo "$SHA  $T/p.tgz" | sha256sum -c - || { say "STOP: fingerprint does not match; nothing installed"; exit 1; }
  tar xzf $T/p.tgz -C $T
  $T/HempCoin-linux64/hempcoind -version | head -1 | grep -q "build 25" || { say "STOP: package is not build 25"; exit 1; }
  say "3/5 stop the node"
  systemctl stop "$UNIT"; for i in $(seq 1 60); do pgrep -x hempcoind >/dev/null || break; sleep 2; done
  pgrep -x hempcoind >/dev/null && { say "STOP: node did not stop; starting it again, nothing installed"; systemctl start "$UNIT"; exit 1; }
  say "4/5 install build 25 and start"
  install -m 755 $T/HempCoin-linux64/hempcoind $BIN/hempcoind && install -m 755 $T/HempCoin-linux64/hempcoin-cli $BIN/hempcoin-cli
  systemctl start "$UNIT"
  say "5/5 waiting for the node to answer"
  for i in $(seq 1 90); do CLI getblockcount >/dev/null 2>&1 && break; sleep 2; done
  sleep 20; state
  rm -rf $T
  say "DONE. Rollback if needed: bash $0 rollback" ;;
rollback)
  [ -f "$BK/hempcoind.prev" ] || { say "STOP: no backup at $BK"; exit 1; }
  systemctl stop "$UNIT"; for i in $(seq 1 60); do pgrep -x hempcoind >/dev/null || break; sleep 2; done
  install -m 755 "$BK/hempcoind.prev" $BIN/hempcoind && install -m 755 "$BK/hempcoin-cli.prev" $BIN/hempcoin-cli
  systemctl start "$UNIT"; sleep 30; state ;;
*) echo "usage: $0 check|upgrade|rollback" ;;
esac
