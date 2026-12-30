#!/bin/bash
# HempCoin MAINNET launch, run as root on a server set up with install_mainnet.sh.
#   seed1:  sudo ./launch_mainnet.sh primary /path/to/thc_snapshot.txt
#   seed2:  sudo ./launch_mainnet.sh backup  /path/to/thc_snapshot.txt
#
# primary: on Tuesday January 19, 2027, 16:00 UTC makes the snapshot blocks 1 to 229 from the launch snapshot file,
#          then makes bootstrap blocks 230 to 729, each in its 32 second slot (the rules refuse anything earlier).
# backup:  follows the chain and makes a bootstrap block only when the primary has missed three slots in a row.
#
# Needs no keys: snapshot blocks carry the fixed migrated balances and bootstrap blocks pay no reward.
set -euo pipefail
MODE="${1:?primary or backup}"; SNAP="${2:?path to thc_snapshot.txt}"
SNAP_SHA=b7504fd3f6cac3c20888f24a2d3e8a31174f57af5061e81954781fc8618ab91a
LAUNCH_SNAPSHOT_TIME=1800374400     # Tuesday January 19, 2027, 16:00 UTC
BOOT_START=1800460800               # Wednesday January 20, 2027, 16:00 UTC: block 230
SPACING=32; FIRST=230; LAST=729
TOTAL=273345514.07657541
D=/home/thc/.hempcoin-main; CONF=$D/hempcoin.conf
thcm() { sudo -u thc /usr/local/bin/hempcoin-cli-main -conf=$CONF -datadir=$D "$@"; }
log() { echo "$(date -u +%H:%M:%S) $*"; }

[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
case "$MODE" in primary|backup) ;; *) echo "mode must be primary or backup"; exit 1;; esac
echo "$SNAP_SHA  $SNAP" | sha256sum -c - >/dev/null || { echo "snapshot file does not match $SNAP_SHA"; exit 1; }
install -o thc -g thc -m 644 "$SNAP" $D/thc_snapshot.txt
grep -q '^thcsnapshot=' "$CONF" || sed -i "/^\[main\]/a thcsnapshot=$D/thc_snapshot.txt" "$CONF"
systemctl restart hempcoind-main
until thcm getblockchaininfo >/dev/null 2>&1; do sleep 2; done
[ "$(thcm getblockchaininfo | python3 -c 'import json,sys; print(json.load(sys.stdin)["chain"])')" = main ] || { echo "not a mainnet node"; exit 1; }
thcm listwallets | grep -q '"launch"' || thcm loadwallet launch >/dev/null 2>&1 || thcm createwallet launch >/dev/null
A=$(thcm -rpcwallet=launch getnewvaultaddress launch 2>/dev/null || thcm -rpcwallet=launch getnewaddress)

height() { thcm getblockcount; }
make_one() { thcm generatetoaddress 1 "$A" 200000000 >/dev/null 2>&1; }

if [ "$MODE" = primary ] && [ "$(height)" -lt 229 ]; then
  while [ "$(date +%s)" -lt $LAUNCH_SNAPSHOT_TIME ]; do log "snapshot blocks at 16:00 UTC Jan 19, waiting ($(( LAUNCH_SNAPSHOT_TIME - $(date +%s) )) s)"; sleep 60; done
  while [ "$(height)" -lt 229 ]; do make_one || sleep 1; done
  T=$(thcm gettxoutsetinfo | python3 -c 'import json,sys; print("%.8f" % json.load(sys.stdin)["total_amount"])')
  [ "$T" = "$TOTAL" ] || { log "!! coins after block 229 are $T, expected $TOTAL. STOP and check."; exit 1; }
  log "snapshot blocks 1 to 229 done, total $T. Claims can be sent now."
fi

while [ "$(height)" -lt $LAST ]; do
  H=$(( $(height) + 1 ))
  SLOT=$(( BOOT_START + (H - FIRST) * SPACING ))
  NOW=$(date +%s)
  if [ "$H" -le 229 ]; then sleep 5; continue; fi            # backup: waits for the primary's snapshot blocks
  if [ "$NOW" -lt "$SLOT" ]; then sleep $(( SLOT - NOW > 30 ? 30 : SLOT - NOW )); continue; fi
  if [ "$MODE" = backup ] && [ "$NOW" -lt $(( SLOT + 3 * SPACING )) ]; then sleep 2; continue; fi
  if make_one; then log "bootstrap block $H"; else sleep 1; fi
done
log "block $LAST reached. Bootstrap done; staking starts at block 730."
sed -i '/^thcsnapshot=/d' "$CONF"
thcm unloadwallet launch >/dev/null 2>&1 || true
systemctl restart hempcoind-main
log "snapshot setting removed and node restarted. The launch wallet holds nothing and can be deleted."
