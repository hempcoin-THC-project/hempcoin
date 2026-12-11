#!/usr/bin/env python3
"""Seedling testnet snapshot. Testnet coins are worthless on purpose.
Block 1: one launch key (private, used once at launch to hand coins to the staking nodes and the faucet).
Block 2: 20 practice keys (published) so anyone can practice importing an old Komodo key and claiming into a vault.
Writes thc_seedling.h (into qtum/src/kernel), seedling_snapshot.txt, practice_keys.json, launch_key.json (private)."""
import os, sys, json, hashlib, secrets, base58, coincurve
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(here))
from build_snapshot import coinbase_txid, p2pkh

def h160(b): return hashlib.new('ripemd160', hashlib.sha256(b).digest()).digest()
def mk(secret, name, amount):
    sk = coincurve.PrivateKey(secret); pub = sk.public_key.format(compressed=True); hh = h160(pub)
    return {'name': name, 'old_R_address': base58.b58encode_check(bytes([60]) + hh).decode(),
            'testnet_address': base58.b58encode_check(bytes([127]) + hh).decode(),
            'komodo_wif': base58.b58encode_check(bytes([188]) + secret + b'\x01').decode(),
            'thc': amount, 'sats': int(amount * 10**8), 'h160': hh.hex()}

lk_path = os.path.join(here, 'launch_key.json')
if os.path.exists(lk_path):
    launch = json.load(open(lk_path))
else:
    launch = mk(secrets.token_bytes(32), 'launch', 60_000_000)
    json.dump(launch, open(lk_path, 'w'), indent=1); os.chmod(lk_path, 0o600)
practice = [mk(hashlib.sha256(f'hempcoin seedling practice key {i}'.encode()).digest(), f'practice{i:02d}', 10_000) for i in range(1, 21)]
blocks = [[(launch['sats'], p2pkh(bytes.fromhex(launch['h160'])))],
          [(k['sats'], p2pkh(bytes.fromhex(k['h160']))) for k in practice]]
txids = []
with open(os.path.join(here, 'seedling_snapshot.txt'), 'w') as f:
    for n, chunk in enumerate(blocks, start=1):
        for amt, spk in chunk: f.write(f'{n} {amt} {spk.hex()}\n')
        txids.append(coinbase_txid(n, chunk))
hdr = ['// Seedling testnet snapshot (worthless practice coins). Made by thc/seedling/make_seedling_snapshot.py.',
       '#ifndef THC_SEEDLING_H', '#define THC_SEEDLING_H', '#ifndef THC_SEEDLING_GENESIS_NONCE', '#define THC_SEEDLING_GENESIS_NONCE 33059', '#define THC_SEEDLING_GENESIS_HASH "00002aa64c2365705c67077ff5475f5f50453d112ed1e378ca3324b6d5254f0e"', '#endif', f'#define THC_SEEDLING_LAST_BLOCK {len(blocks)}',
       '#define THC_SEEDLING_COINBASES std::vector<uint256>{ \\'] + [f'    uint256{{"{t}"}}, \\' for t in txids] + ['}', '#endif', '']
open(os.path.join(os.environ.get('QTUM_SRC', '/home/claude/qtum/src'), 'kernel', 'thc_seedling.h'), 'w').write('\n'.join(hdr))
json.dump([{k: v for k, v in p.items() if k != 'h160'} for p in practice], open(os.path.join(here, 'practice_keys.json'), 'w'), indent=1)
print('launch', launch['testnet_address'], 'coinbases', txids)
