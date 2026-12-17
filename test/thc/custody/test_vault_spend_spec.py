#!/usr/bin/env python3
"""Custody spec check: a vault spend made by the node is rebuilt from the published rules alone.

For custody providers that sign THC without the node wallet. Steps (regtest, throwaway keys):
  1. the node's wallet funds a thc1z vault and signs a spend from it;
  2. this script decodes the vault address itself (bech32m, witness version 2, 32 byte program);
  3. checks the program is SHA256 of the public key in the witness;
  4. computes the signature hash itself: BIP143 (SegWit v0) with SIGHASH_ALL, script code OP_2 PUSH32 <program>,
     the coin's amount; no sighash byte is appended to the signature;
  5. verifies the 2,420 byte signature with an independent ML-DSA-44 verifier (vault_verify.c, context
     "THC quantum vault v1") and checks that a changed hash, amount or output makes it fail;
  6. writes a worked example (all values in hex) to vault_spend_example.json.
Needs HEMPCOIND and VAULT_VERIFY (the compiled vault_verify.c).
"""
import hashlib, json, os, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import test_one_to_one_claim as o
t = o.t
t.PORT = 18995; t.DD = '/tmp/thc_custody_spec'
rpc = t.rpc
VERIFY = os.environ.get('VAULT_VERIFY', '/tmp/vault_verify')
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


# ---- bech32m (BIP350), written from the spec
CH = 'qpzry9x8gf2tvdw0s3jn54khce6mua7l'


def polymod(v):
    g = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]; c = 1
    for x in v:
        b = c >> 25; c = (c & 0x1ffffff) << 5 ^ x
        for i in range(5): c ^= g[i] if (b >> i) & 1 else 0
    return c


def decode_addr(a):
    a = a.lower(); hrp, data = a[:a.rfind('1')], [CH.index(x) for x in a[a.rfind('1') + 1:]]
    ok = polymod([ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp] + data) == 0x2bc830a3
    ver, five = data[0], data[1:-6]
    acc = bits = 0; prog = []
    for x in five:
        acc = acc << 5 | x; bits += 5
        while bits >= 8: bits -= 8; prog.append(acc >> bits & 0xff)
    return hrp, ok, ver, bytes(prog)


# ---- BIP143 signature hash, written from the spec
def dsha(b): return hashlib.sha256(hashlib.sha256(b).digest()).digest()
def ser_cs(n): return bytes([n]) if n < 0xfd else b'\xfd' + struct.pack('<H', n)


def bip143(tx, n, script_code, amount):
    prev = b''.join(bytes.fromhex(i['txid'])[::-1] + struct.pack('<I', i['vout']) for i in tx['vin'])
    seq = b''.join(struct.pack('<I', i['sequence']) for i in tx['vin'])
    outs = b''.join(struct.pack('<q', round(v['value'] * 1e8)) + ser_cs(len(bytes.fromhex(v['scriptPubKey']['hex']))) + bytes.fromhex(v['scriptPubKey']['hex']) for v in tx['vout'])
    i = tx['vin'][n]
    pre = (struct.pack('<i', tx['version']) + dsha(prev) + dsha(seq) + bytes.fromhex(i['txid'])[::-1] + struct.pack('<I', i['vout']) +
           ser_cs(len(script_code)) + script_code + struct.pack('<q', amount) + struct.pack('<I', i['sequence']) + dsha(outs) +
           struct.pack('<I', tx['locktime']) + struct.pack('<I', 1))
    return dsha(pre), pre


def verify(pub, msg, sig):
    r = subprocess.run([VERIFY], input=f'{pub.hex()} {msg.hex()} {sig.hex()}\n', capture_output=True, text=True)
    return r.stdout.strip() == 'VALID'


def main():
    import shutil
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = o.start()
    try:
        rpc('createwallet', 'w'); W = o.w('w')
        rpc('generatetoaddress', 2200, W('getnewaddress', '', 'legacy'))
        vault = W('getnewvaultaddress', 'custody')
        fund = W('sendtoaddress', vault, 1234.5)
        rpc('generatetoaddress', 1, W('getnewaddress', '', 'legacy'))
        vout = [v for v in rpc('getrawtransaction', fund, True)['vout'] if v['scriptPubKey'].get('address') == vault][0]
        amount = round(vout['value'] * 1e8)
        dest = W('getnewvaultaddress', 'dest')
        raw = rpc('createrawtransaction', [{'txid': fund, 'vout': vout['n']}], {dest: 1234.49})
        st = W('signrawtransactionwithwallet', raw)
        check('node signs a spend from the vault', st['complete'])
        ok, why = t.accept(st['hex'])
        check('the network accepts it', ok, why)
        tx = rpc('decoderawtransaction', st['hex'])

        hrp, cs_ok, ver, prog = decode_addr(vault)
        check('address decodes as bech32m, witness version 2, 32 byte program', cs_ok and ver == 2 and len(prog) == 32, f'hrp {hrp}')
        spk = bytes.fromhex(vout['scriptPubKey']['hex'])
        check('output script is OP_2 PUSH32 <program> (0x52 0x20 ...)', spk == b'\x52\x20' + prog)
        wit = [bytes.fromhex(x) for x in tx['vin'][0]['txinwitness']]
        check('witness is exactly <signature 2420 bytes> <public key 1312 bytes>', len(wit) == 2 and len(wit[0]) == 2420 and len(wit[1]) == 1312)
        check('program = SHA256(public key)', hashlib.sha256(wit[1]).digest() == prog)
        sh, preimage = bip143(tx, 0, spk, amount)
        check('independent ML-DSA-44 verifier accepts the signature over our own BIP143 hash', verify(wit[1], sh, wit[0]))
        bad = bytearray(sh); bad[0] ^= 1
        check('a changed hash fails', not verify(wit[1], bytes(bad), wit[0]))
        check('a different amount fails', not verify(wit[1], bip143(tx, 0, spk, amount + 1)[0], wit[0]))
        tx2 = json.loads(json.dumps(tx)); tx2['vout'][0]['value'] = 1234.48
        check('a different output fails', not verify(wit[1], bip143(tx2, 0, spk, amount)[0], wit[0]))
        sh_rev = sh[::-1]
        check('the hash is signed in raw digest order (reversed fails)', not verify(wit[1], sh_rev, wit[0]))
        ex = {'note': 'regtest, throwaway keys; THC mainnet addresses use hrp thc', 'address': vault, 'hrp': hrp,
              'witness_version': 2, 'program': prog.hex(), 'scriptPubKey': spk.hex(), 'amount_sats': amount,
              'unsigned_tx': raw, 'bip143_preimage': preimage.hex(), 'sighash': sh.hex(),
              'context': 'THC quantum vault v1', 'public_key': wit[1].hex(), 'signature': wit[0].hex(),
              'signed_tx': st['hex'], 'txid': tx['txid']}
        json.dump(ex, open(os.path.join(HERE, 'vault_spend_example.json'), 'w'), indent=1)
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
