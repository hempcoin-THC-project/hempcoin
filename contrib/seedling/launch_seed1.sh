#!/bin/bash
# Seedling launch, run ONCE on seed1 after install.sh seed and stake_setup.sh on every staker:
#   sudo LAUNCH_WIF=... bash launch_seed1.sh VAULT_SEED1 VAULT_SEED2 VAULT_SEED3 FAUCET_ADDRESS
# Mines blocks 1 and 2 (snapshot), pays 250 coins of 60,000 to each staker vault and 5M to the faucet
# in block 3, then mines the zero reward bootstrap to block 502. Staking starts at 503.
set -euo pipefail
: "${LAUNCH_WIF:?set LAUNCH_WIF}"
V1=$1; V2=$2; V3=$3; F=$4
D=/home/thc/.hempcoin; CONF=$D/hempcoin.conf
RAW=https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling
curl -fsSL -o $D/seedling_snapshot.txt $RAW/seedling_snapshot.txt
curl -fsSL -o /usr/local/bin/launch_split.py $RAW/launch_split.py
chown thc:thc $D/seedling_snapshot.txt
sed -i "/^\[test\]/a thcsnapshot=$D/seedling_snapshot.txt" "$CONF"
systemctl restart hempcoind
until thc getblockchaininfo >/dev/null 2>&1; do sleep 2; done
[ "$(thc getblockcount)" = 0 ] || { echo "chain already started, height $(thc getblockcount)"; exit 1; }
thc createwallet launch >/dev/null
thc -rpcwallet=launch importoldkeys "[\"$LAUNCH_WIF\"]" >/dev/null
A=$(thc -rpcwallet=launch getnewaddress)
thc generatetoaddress 2 "$A" 200000000 >/dev/null
echo "== snapshot mined, balance $(thc -rpcwallet=launch getbalance)"
sudo -u thc python3 /usr/local/bin/launch_split.py "/usr/local/bin/hempcoin-cli -conf=$CONF -datadir=$D -rpcwallet=launch" \
  "[{\"address\":\"$V1\",\"count\":250,\"amount\":60000},{\"address\":\"$V2\",\"count\":250,\"amount\":60000},{\"address\":\"$V3\",\"count\":250,\"amount\":60000},{\"address\":\"$F\",\"count\":1,\"amount\":5000000}]" "$V1"
while [ "$(thc getblockcount)" -lt 502 ]; do thc generatetoaddress 50 "$A" 200000000 >/dev/null 2>&1 || true; echo "height $(thc getblockcount)"; done
sed -i '/^thcsnapshot=/d' "$CONF"
thc unloadwallet launch >/dev/null
systemctl restart hempcoind
echo "== bootstrap done at 502. Staking starts at 503. The launch wallet is unloaded; delete $D/seedling/wallets/launch or keep it offline."
