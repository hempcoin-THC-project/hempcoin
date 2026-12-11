#!/bin/bash
# Seedling: make this node a staker. Run after install.sh seed:  sudo bash stake_setup.sh
# Makes one standalone quantum vault, keeps its seed in a root-only file the node reads at start,
# and prints the vault address to fund. Run it once per staking node.
set -euo pipefail
D=/home/thc/.hempcoin; SEEDF=$D/vaultseeds; CONF=$D/hempcoin.conf
until thc getblockchaininfo >/dev/null 2>&1; do sleep 2; done
if [ ! -s "$SEEDF" ]; then
  V=$(thc createquantumvault)
  echo "$V" | python3 -c 'import json,sys; print(json.load(sys.stdin)["seed"])' > "$SEEDF"
  echo "$V" | python3 -c 'import json,sys; print(json.load(sys.stdin)["address"])' > $D/vaultaddress
  chown thc:thc "$SEEDF" $D/vaultaddress; chmod 600 "$SEEDF"
fi
grep -q '^vaultstakingseedfile=' "$CONF" || sed -i "/^\[test\]/a vaultstakingseedfile=$SEEDF" "$CONF"
systemctl restart hempcoind
echo "== staking vault for this node (fund it at launch):"
cat $D/vaultaddress
