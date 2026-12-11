#!/bin/bash
# Seedling end to end self test. Run on any Seedling node as root:  bash selftest.sh
# Uses a throwaway wallet "selftest", the public faucet and one published practice key. Prints PASS/FAIL per check.
set -u
RAW=https://raw.githubusercontent.com/hempcoin-THC-project/hempcoin/claude/seedling/contrib/seedling
EXP=${EXP:-https://explorer.hempcoin.org}
W="thc -rpcwallet=selftest"
P=0; F=0
ok()   { echo "PASS  $1"; P=$((P+1)); }
bad()  { echo "FAIL  $1  ($2)"; F=$((F+1)); }
chk()  { if eval "$2"; then ok "$1"; else bad "$1" "${3:-}"; fi; }
waitconf() { # txid, wallet cmd, seconds
  for i in $(seq 1 $3); do c=$($2 gettransaction "$1" 2>/dev/null | python3 -c 'import json,sys;print(json.load(sys.stdin).get("confirmations",0))' 2>/dev/null); [ "${c:-0}" -ge 1 ] && return 0; sleep 1; done; return 1; }

echo "== Seedling self test on $(hostname), $(date -u)"
I=$(thc getblockchaininfo)
read HB HH HC <<< "$(echo "$I" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["blocks"],d["headers"],d["chain"])')"
chk "node on test chain and synced (height $HB)" '[ "$HC" = test ] && [ "$HB" = "$HH" ] && [ "$HB" -gt 503 ]'
chk "connected to 2 or more peers" '[ "$(thc getconnectioncount)" -ge 2 ]'
EH=$(curl -fsS $EXP/api/stats | python3 -c 'import json,sys;print(json.load(sys.stdin)["height"])')
chk "explorer within 3 blocks of this node ($EH)" '[ $(( HB - ${EH:-0} )) -le 3 ] && [ $(( ${EH:-0} - HB )) -le 3 ]'
Q=$(thc getquantumstatus 2>&1)
chk "getquantumstatus answers, canary not spent" 'echo "$Q" | grep -q canary && ! echo "$Q" | grep -qi "\"canary_spent\": true"'

thc unloadwallet selftest >/dev/null 2>&1; rm -rf /home/thc/.hempcoin/seedling/wallets/selftest
thc createwallet selftest >/dev/null
V1=$($W getnewvaultaddress one); V2=$($W getnewvaultaddress two); L=$($W getnewaddress "" legacy 2>/dev/null || $W getnewaddress)
chk "new vault address starts with tthc1z" '[[ "$V1" == tthc1z* ]]' "$V1"

# 1. Faucet
R=$(curl -fsS -X POST $EXP/api/faucet -H 'Content-Type: application/json' -d "{\"address\":\"$V1\"}")
FT=$(echo "$R" | python3 -c 'import json,sys;print(json.load(sys.stdin).get("txid",""))' 2>/dev/null)
chk "faucet sends 100 test THC" '[ -n "$FT" ]' "$R"
R2=$(curl -sS -X POST $EXP/api/faucet -H 'Content-Type: application/json' -d "{\"address\":\"$V1\"}")
chk "faucet refuses the same address twice a day" 'echo "$R2" | grep -q "already"' "$R2"
[ -n "$FT" ] && chk "faucet coins confirmed in this wallet" 'waitconf "$FT" "$W" 240'

# 2. Practice key: import, claim rule, claim
PK=$(curl -fsSL $RAW/practice_keys.json | python3 -c '
import json,sys,subprocess
for k in reversed(json.load(sys.stdin)):
    print(k["komodo_wif"], k["testnet_address"]); break')
read WIF PADDR <<< "$PK"
$W importoldkeys "[\"$WIF\"]" >/dev/null 2>&1; sleep 5; unset WIF
OLD=$($W listunspent 0 9999999 "[\"$PADDR\"]" | python3 -c 'import json,sys;print(sum(u["amount"] for u in json.load(sys.stdin)))')
if [ "${OLD%.*}" -ge 1 ] 2>/dev/null; then
  ok "practice key $PADDR imported with $OLD old style THC"
  U=$($W listunspent 0 9999999 "[\"$PADDR\"]" | python3 -c 'import json,sys;u=json.load(sys.stdin)[0];print(u["txid"],u["vout"],u["amount"])')
  read UT UV UA <<< "$U"
  RAWTX=$(thc createrawtransaction "[{\"txid\":\"$UT\",\"vout\":$UV}]" "{\"$L\":$(python3 -c "print(round($UA-0.01,8))")}")
  STX=$($W signrawtransactionwithwallet "$RAWTX" | python3 -c 'import json,sys;print(json.load(sys.stdin)["hex"])')
  E=$(thc testmempoolaccept "[\"$STX\"]")
  chk "claim rule: old coins can not go to an old style address" 'echo "$E" | grep -q "\"allowed\": false"' "$E"
  CT=$($W sendtoaddress "$V2" 9000 2>&1)
  chk "claim old coins into a vault" '[[ "$CT" =~ ^[0-9a-f]{64}$ ]]' "$CT"
  [[ "$CT" =~ ^[0-9a-f]{64}$ ]] && chk "claim confirmed on chain" 'waitconf "$CT" "$W" 240'
else
  echo "SKIP  practice key $PADDR already claimed by someone; claim checks skipped"
fi

# 3. Vault to vault payment and explorer
V3=$($W getnewvaultaddress three)
ST=$($W sendtoaddress "$V3" 10 2>&1)
chk "vault to vault send" '[[ "$ST" =~ ^[0-9a-f]{64}$ ]]' "$ST"
[[ "$ST" =~ ^[0-9a-f]{64}$ ]] && chk "send confirmed" 'waitconf "$ST" "$W" 240' && \
  { sleep 70; chk "explorer shows the transaction" 'curl -fsS $EXP/api/tx/$ST | grep -q "$ST"'; \
    chk "explorer shows the vault address balance" 'curl -fsS $EXP/api/address/$V3 | grep -q "10"'; }

# 4. Signing and staking seeds
SIG=$($W signmessage "$V1" "seedling self test" 2>&1)
chk "sign message with a vault address" '[ "$(thc verifymessage "$V1" "$SIG" "seedling self test" 2>&1)" = true ]' "$SIG"
NS=$($W getvaultstakingseeds | python3 -c 'import json,sys;print(len(json.load(sys.stdin)))')
chk "getvaultstakingseeds finds the funded vaults ($NS)" '[ "${NS:-0}" -ge 1 ]'
VS=$(thc getvaultstakinginfo 2>/dev/null | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d.get("running"),d.get("blocks_staked",0))' 2>/dev/null)
echo "INFO  this node's staker: $VS"

thc unloadwallet selftest >/dev/null 2>&1
echo "== $P passed, $F failed"
