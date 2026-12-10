#!/bin/bash
# End to end: THC regtest node + local Base (hardhat node on 8545), with the launch vault setup:
# owner = relayer, approver = cosigner alone, guardians = 3 agreed people, 2 required, 14 day wait.
# Honest flows and attacks by a stolen relayer key, a lying owner, or anyone on either chain.
set -e
cd "$(dirname "$0")/.."
B=/home/claude/qtum/build/bin; D=/tmp/bre2e
C="$B/qtum-cli -regtest -datadir=$D -rpcport=19971 -rpcuser=u -rpcpassword=p"
j() { python3 -c "import json,sys;print(json.load(sys.stdin)$1)"; }
acct() { grep "Account #$1:" /tmp/hh.log | grep -o "0x[0-9a-fA-F]\{40\}"; }
key() { grep -A1 "Account #$1:" /tmp/hh.log | grep -o "0x[0-9a-f]\{64\}"; }
start() { $B/qtumd -regtest -datadir=$D -rpcport=19971 -port=19981 -rpcuser=u -rpcpassword=p -listen=0 -fallbackfee=0.001 -txindex=1 -daemon "$@" >/dev/null; for i in $(seq 30); do $C getblockcount >/dev/null 2>&1 && break; sleep 1; done; }
mine() { $C generatetoaddress $1 $U >/dev/null; }
coins() { $C -rpcwallet=bridge listguardedvaults | python3 -c "import json,sys;print([v['coins'] for v in json.load(sys.stdin)['owned'] if v['address']=='$1'][0])"; }
markof() { node -e "console.log('54484352'+process.argv[1].slice(2,66)+Number(process.argv[1].split(':')[1]).toString(16).padStart(8,'0'))" $1; }
$C stop >/dev/null 2>&1 || true; sleep 3; rm -rf $D; mkdir $D
TOK=$(GUARDIAN=$(acct 0) BRIDGE=$(acct 1) ATTESTER=$(acct 3) DAILY_LIMIT=100000 ADDR_PREFIX=qcrt1 npx hardhat run scripts/deploy.js --network localhost 2>/dev/null | tail -1 | j "['token']")
echo "token $TOK"
start
for w in bridge cosig g1 g2 g3 sneak user; do $C createwallet $w >/dev/null; $C -rpcwallet=$w getnewvaultaddress >/dev/null; done
OWN=$($C -rpcwallet=bridge enablemessaging | j "['address']")
COS=$($C -rpcwallet=cosig enablemessaging | j "['address']")
SNK=$($C -rpcwallet=sneak enablemessaging | j "['address']")
G1=$($C -rpcwallet=g1 enablemessaging | j "['address']"); G2=$($C -rpcwallet=g2 enablemessaging | j "['address']"); G3=$($C -rpcwallet=g3 enablemessaging | j "['address']")
V=$($C -rpcwallet=bridge createguardedvault "[\"$COS\"]" "[\"$G1\",\"$G2\",\"$G3\"]" 2 14 Bridge | j "['address']")
EXTRA=$($C -rpcwallet=bridge createguardedvault "[\"$COS\",\"$SNK\"]" "[\"$G1\",\"$G2\",\"$G3\"]" 2 14 Extra | j "['address']")
OWNG=$($C -rpcwallet=bridge createguardedvault "[\"$COS\"]" "[\"$SNK\",\"$G2\",\"$G3\"]" 2 14 OwnGuardians | j "['address']")
echo "vault $V"
$C stop >/dev/null; sleep 8; start -basebridge=$V -basetoken=$TOK -wallet=bridge -wallet=cosig -wallet=g1 -wallet=g2 -wallet=g3 -wallet=sneak -wallet=user
sleep 2
U=$($C -rpcwallet=user getnewaddress); mine 2100
export THC_NODE=http://u:p@127.0.0.1:19971 BRIDGE_VAULT=$V BRIDGE_OWNER=$OWN BRIDGE_GUARDIANS=$G1,$G2,$G3 BASE_RPC=http://127.0.0.1:8545 BASE_TOKEN=$TOK LARGE_DEPOSIT=200 ALLOW_SINGLE_SOURCE=1
REL="env THC_RPC=http://u:p@127.0.0.1:19971/wallet/bridge STATE=$D/relayer.json RELAYER_KEY=$(key 1) node relayer/bridge.js"
COSI="env THC_RPC=http://u:p@127.0.0.1:19971/wallet/cosig STATE=$D/cosigner.json ATTESTER_KEY=$(key 3) node relayer/bridge.js"
round() { $REL relayer; $COSI cosigner; $REL relayer; mine 1; }
ME=$(acct 2)
$C -rpcwallet=cosig listguardedvaults >/dev/null

echo "--- the cosigner refuses vaults one key could empty"
BRIDGE_VAULT=$EXTRA INIT_STATE=1 STATE=$D/x1.json $COSI cosigner || true
BRIDGE_VAULT=$OWNG INIT_STATE=1 STATE=$D/x2.json $COSI cosigner || true
$COSI cosigner || true   # no state file and no INIT_STATE: refuses to start blind
INIT_STATE=1 $COSI cosigner

echo "--- a large deposit (250 THC, over LARGE_DEPOSIT=200) waits 500 confirmations"
$C -rpcwallet=user sendtobase $ME 250 >/dev/null
mine 121; round
echo "supply after 121 confirmations: $(node test/supply.js)"
mine 380; round
echo "supply after 501 confirmations: $(node test/supply.js)"

echo "--- three 90 THC deposits in ONE transaction: only what stays under LARGE_DEPOSIT (180 of 270) goes at 120, the rest waits 500"
TAG=54484342$(echo ${ME#0x} | tr 'A-F' 'a-f')
python3 test/multideposit.py "$C" $V 3 90 $TAG >/dev/null
mine 121; round
echo "supply after 121 confirmations: $(node test/supply.js)"
mine 380; round; round
echo "supply after 501 confirmations: $(node test/supply.js)"
$REL reserves

echo "--- redeem 100 THC on Base to a vault address"
UA=$($C -rpcwallet=user getnewvaultaddress)
node test/redeem.js $UA 100
round
echo "user received back on THC: $($C -rpcwallet=user getreceivedbyaddress $UA)"
RTX=$(python3 -c "import json;d=json.load(open('$D/relayer.json'))['redeemed'];print([k for k,v in d.items() if v.get('request')][0])")

echo "--- the contract refuses a redeem to an old style address outright"
node test/redeem.js $($C -rpcwallet=user getnewaddress "" legacy) 30 2>&1 | grep -o "BadAddress" | head -1
echo "--- redeem 30 THC to a mistyped address and 10 THC to the bridge vault itself: both refunded on Base, less the fee"
node test/redeem.js qcrt1zqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq 30
node test/redeem.js $V 10
round; round
echo "redeemer balance on Base: $(node test/balance.js $ME) (expect 419.9: 520 minted, 100, 30 and 10 burned, 29.95 and 9.95 refunded)"

echo "--- attack 1: stolen relayer key asks to mint for a deposit that does not exist"
node test/rogue.js request 0x$(openssl rand -hex 32) 0 5000
$COSI cosigner
echo "--- attack 2: stolen relayer key inflates a real deposit"
DEP2=$($C -rpcwallet=user sendtobase $ME 10 | j "['txid']"); mine 121
VOUT=$($C getrawtransaction $DEP2 1 | python3 -c "import json,sys;print([o['n'] for o in json.load(sys.stdin)['vout'] if o['scriptPubKey'].get('address')=='$V'][0])")
node test/rogue.js request 0x$DEP2 $VOUT 10000
$COSI cosigner
echo "--- attack 3: stolen relayer key asks for refunds of the redeem that was already paid"
node test/rogue.js refund $RTX thief; $COSI cosigner
node test/rogue.js refund $RTX burner; $COSI cosigner
echo "--- attack 4: stolen relayer key sends a new redeem's coins to itself"
node test/redeem.js $UA 20
THIEF=$($C -rpcwallet=bridge getnewvaultaddress)
LOG=$(node test/lastredeem.js)
$C -rpcwallet=bridge guardedsend $V $THIEF 19.95 "redeem $LOG" $(markof $LOG) >/dev/null
sleep 1; $COSI cosigner
echo "--- attack 5: replay of the first, already paid redeem"
$C -rpcwallet=bridge listapprovals >/dev/null
$C -rpcwallet=bridge guardedsend $V $THIEF 5 "redeem $RTX" $(markof $RTX) >/dev/null
sleep 1; $COSI cosigner
echo "--- attack 6: stolen relayer key disguises a payment to itself as a merge"
$C -rpcwallet=bridge listapprovals >/dev/null
$C -rpcwallet=bridge guardedsend $V $THIEF 1 "merge" 54484352$(printf '0%.0s' {1..72}) >/dev/null
sleep 1; $COSI cosigner
echo "--- attack 7: the owner sends a guardian a lying invite (claims 3 guardians and 24 days for a weak vault)"
WEAK=$($C -rpcwallet=bridge createguardedvault "[\"$COS\"]" "[\"$G1\"]" 1 1 Weak | j "['address']")
WS=$($C -rpcwallet=bridge listguardedvaults | python3 -c "import json,sys;print([v['script'] for v in json.load(sys.stdin)['owned'] if v['name']=='Weak'][0])")
$C -rpcwallet=bridge sendmessage $G2 "THC/1 {\"t\":\"invite\",\"address\":\"$WEAK\",\"script\":\"$WS\",\"name\":\"Looks safe\",\"owner\":\"$OWN\",\"approvers\":[\"$COS\"],\"guardians\":[\"$G1\",\"$G2\",\"$G3\"],\"required\":3,\"delay_blocks\":64800}" >/dev/null
sleep 2
echo "guardian 2 now guards: $($C -rpcwallet=g2 listguardedvaults | python3 -c "import json,sys;print(sorted(g['name'] for g in json.load(sys.stdin)['guarding']))")"
echo "--- attack 8: anyone writes a fake release marker for the 20 THC redeem, then the cosigner loses its state and rebuilds"
$C -rpcwallet=user send "[{\"data\":\"$(markof $LOG)\"}]" >/dev/null; mine 1
mv $D/cosigner.json $D/cosigner.lost
THC_RPC=http://u:p@127.0.0.1:19971/wallet/cosig STATE=$D/cosigner.json THC_FROM_HEIGHT=2100 node relayer/bridge.js rebuild
echo "--- attack 9: replay of the first redeem against the rebuilt cosigner"
$C -rpcwallet=bridge listapprovals >/dev/null
$C -rpcwallet=bridge guardedsend $V $THIEF 5 "redeem $RTX" $(markof $RTX) >/dev/null
sleep 1; $COSI cosigner

echo "--- the honest flow still works: mint the 10 THC deposit, pay the 20 THC redeem (the fake marker blocked nothing)"
round; round
echo "user received back on THC: $($C -rpcwallet=user getreceivedbyaddress $UA) (99.95 + 19.95)"
echo "thief received: $($C -rpcwallet=bridge getreceivedbyaddress $THIEF)"

echo "--- an untagged 3 THC deposit is returned to whoever paid it, and can never be minted afterwards"
FUND=$($C -rpcwallet=user getnewaddress); $C -rpcwallet=user sendtoaddress $FUND 4 >/dev/null; mine 1
BADTX=$($C -rpcwallet=user -named send outputs="[{\"$V\":3}]" options="{\"inputs\":[$( $C -rpcwallet=user listunspent 1 9999 "[\"$FUND\"]" | python3 -c "import json,sys;u=json.load(sys.stdin)[0];print(json.dumps({'txid':u['txid'],'vout':u['vout']}))")],\"change_address\":\"$FUND\"}" | j "['txid']")
mine 121; $REL relayer
BVOUT=$($C getrawtransaction $BADTX 1 | python3 -c "import json,sys;print([o['n'] for o in json.load(sys.stdin)['vout'] if o['scriptPubKey'].get('address')=='$V'][0])")
$REL return $BADTX:$BVOUT
sleep 1; $COSI cosigner; $REL relayer; mine 1
echo "the payer got back: $($C -rpcwallet=user getreceivedbyaddress $FUND) (4 funded, about 1 of change, plus 2.95 returned)"
node test/rogue.js request 0x$BADTX $BVOUT 3; $COSI cosigner; echo "supply after a mint request for the returned deposit: $(node test/supply.js)"

echo "--- 8 small deposits, then the vault merges its coins (fee paid from a donated buffer)"
for i in $(seq 8); do $C -rpcwallet=user sendtobase $ME 1 >/dev/null; done
$C -rpcwallet=user sendtoaddress $V 5 >/dev/null   # an untagged donation: held, never minted
mine 121
round
echo "vault coins before merge: $(coins $V)"
$REL relayer; MERGE_BUFFER=5 $COSI cosigner; $REL relayer; mine 1
echo "vault coins after merge: $(coins $V)"
echo "supply on Base: $(node test/supply.js)"
$REL reserves
echo "--- watch role"
STATE=$D/watch.json node relayer/bridge.js watch || true
$C stop >/dev/null
