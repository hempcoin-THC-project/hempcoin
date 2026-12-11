#!/usr/bin/env python3
"""Seedling launch helper: pay many equal outputs to one vault address (staking needs many coins, since a coin
that stakes rests 500 blocks). Usage: launch_split.py CLI_CMD PAYOUTS_JSON CHANGE_VAULT
PAYOUTS_JSON: [{"address": "tthc1z...", "count": 250, "amount": 60000}, {"address": "...", "count": 1, "amount": 5000000}]
Builds the transaction, funds it from the wallet with change to CHANGE_VAULT, signs and sends it."""
import json, subprocess, sys
cli = sys.argv[1].split(); payouts = json.loads(sys.argv[2]); change = sys.argv[3]
def rpc(*a):
    out = subprocess.run(cli + [str(x) if not isinstance(x, (dict, list)) else json.dumps(x) for x in a], capture_output=True, text=True)
    if out.returncode: sys.exit(out.stderr)
    s = out.stdout.strip()
    try: return json.loads(s)
    except ValueError: return s
def varint(n): return bytes([n]) if n < 0xfd else (b'\xfd' + n.to_bytes(2, 'little') if n <= 0xffff else b'\xfe' + n.to_bytes(4, 'little'))
outs = []
for p in payouts:
    spk = bytes.fromhex(rpc('validateaddress', p['address'])['scriptPubKey'])
    sats = int(round(p['amount'] * 10**8))
    outs += [(sats, spk)] * int(p['count'])
tx = (2).to_bytes(4, 'little') + varint(0) + varint(len(outs))
for v, spk in outs: tx += v.to_bytes(8, 'little') + varint(len(spk)) + spk
tx += (0).to_bytes(4, 'little')
funded = rpc('fundrawtransaction', tx.hex(), {'changeAddress': change})
signed = rpc('signrawtransactionwithwallet', funded['hex'])
if not signed.get('complete'): sys.exit('signing incomplete: ' + json.dumps(signed.get('errors')))
print(rpc('sendrawtransaction', signed['hex'], 0))
