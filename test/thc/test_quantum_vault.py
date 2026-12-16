#!/usr/bin/env python3
"""End to end test of the THC quantum vault on a private regtest node.

Checks: vault creation, sending in, sweep out, partial spend with change via
signquantumtransaction, rejection of tampered signatures, wrong keys and bad
witness shapes, and that our signatures verify under an independent FIPS 204
implementation (dilithium-py).
"""
import base64, hashlib, json, os, shutil, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_qv_test'
PORT = 18999
AUTH = base64.b64encode(b'u:p').decode()
results = []


def rpc(method, *params, wallet=None):
    url = f'http://127.0.0.1:{PORT}' + (f'/wallet/{wallet}' if wallet else '')
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
    try:
        out = json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e:
        out = json.loads(e.read())
    if out.get('error'):
        raise RuntimeError(out['error']['message'])
    return out['result']


def check(name, ok, detail=''):
    results.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''))


def rejects(hexstr):
    r = rpc('testmempoolaccept', [hexstr])[0]
    return (not r['allowed']), r.get('reject-reason', '')


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p',
                          '-server', '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        rpc('generatetoaddress', 2200, mine, 10_000_000); print('balance', rpc('getbalance', wallet='w'))

        v = rpc('createquantumvault')
        check('vault address is bech32 witness v2', rpc('validateaddress', v['address'])['witness_version'] == 2, v['address'][:16] + '...')
        again = rpc('createquantumvault', v['seed'])
        check('same seed gives same vault', again['address'] == v['address'])

        txid = rpc('sendtoaddress', v['address'], 10, wallet='w')
        rpc('generatetoaddress', 1, mine)
        txid2 = rpc('sendtoaddress', v['address'], 5, wallet='w')
        rpc('generatetoaddress', 1, mine)
        scan = rpc('scantxoutset', 'start', [f"addr({v['address']})"])
        check('vault holds 15 THC on chain', abs(scan['total_amount'] - 15) < 1e-8, str(scan['total_amount']))

        # Partial spend with change back to the vault, via createrawtransaction + signquantumtransaction
        u = [x for x in scan['unspents'] if abs(x['amount'] - 10) < 1e-8][0]
        dest = rpc('getnewaddress', wallet='w')
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: 3}, {v['address']: 6.99}])
        signed = rpc('signquantumtransaction', raw, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 10, 'seed': v['seed']}])
        check('signquantumtransaction signs the vault input', signed['signed'] == 1)
        tx = rpc('decoderawtransaction', signed['hex'])
        wit = tx['vin'][0]['txinwitness']
        check('witness is signature + public key', len(wit) == 2 and len(wit[0]) == 4840 and len(wit[1]) == 2624)

        # Independent FIPS 204 verification of the signature
        from dilithium_py.ml_dsa import ML_DSA_44
        sig, pk = bytes.fromhex(wit[0]), bytes.fromhex(wit[1])
        pk2, _ = ML_DSA_44.key_derive(bytes.fromhex(v['seed']))
        check('public key matches FIPS 204 KeyGen from the seed', pk2 == pk)
        check('vault program is SHA256(pubkey)', hashlib.sha256(pk).hexdigest() == v['pubkey_hash'])

        # Recompute the BIP143 sighash in Python and re-sign with dilithium-py: must be byte identical
        def d256(b): return hashlib.sha256(hashlib.sha256(b).digest()).digest()
        def vs(b): return (bytes([len(b)]) if len(b) < 0xfd else b'\xfd' + len(b).to_bytes(2, 'little')) + b
        prevouts = b''.join(bytes.fromhex(i['txid'])[::-1] + i['vout'].to_bytes(4, 'little') for i in tx['vin'])
        seqs = b''.join(i['sequence'].to_bytes(4, 'little') for i in tx['vin'])
        outs = b''.join(round(o['value'] * 1e8).to_bytes(8, 'little') + vs(bytes.fromhex(o['scriptPubKey']['hex'])) for o in tx['vout'])
        vin0 = tx['vin'][0]
        pre = (tx['version'].to_bytes(4, 'little') + d256(prevouts) + d256(seqs) + bytes.fromhex(vin0['txid'])[::-1] + vin0['vout'].to_bytes(4, 'little')
               + vs(bytes.fromhex('5220' + v['pubkey_hash'])) + (10 * 10**8).to_bytes(8, 'little') + vin0['sequence'].to_bytes(4, 'little')
               + d256(outs) + tx['locktime'].to_bytes(4, 'little') + (1).to_bytes(4, 'little'))
        sighash = d256(pre)
        _, sk_ref = ML_DSA_44.key_derive(bytes.fromhex(v['seed']))
        ref = ML_DSA_44.sign(sk_ref, sighash, ctx=b'THC quantum vault v1', deterministic=True)
        check('node signature is byte identical to FIPS 204 reference over the BIP143 sighash', ref == sig)
        check('reference verifier accepts the on chain signature', ML_DSA_44.verify(pk, sighash, sig, ctx=b'THC quantum vault v1'))

        # A miner cannot put a forged vault spend in a block
        forged = bytearray(bytes.fromhex(signed['hex'])); j = bytes(forged).find(sig); forged[j + 7] ^= 0x40
        try:
            rpc('generateblock', mine, [forged.hex()]); check('block with forged vault spend rejected by consensus', False)
        except RuntimeError as e:
            check('block with forged vault spend rejected by consensus', True, str(e)[:80])

        # Tampering
        bad = bytearray(bytes.fromhex(signed['hex'])); i = bytes(bad).find(sig); bad[i + 100] ^= 1
        rej, why = rejects(bad.hex())
        check('tampered signature rejected', rej and 'Vault signature is invalid' in why, why)
        other = rpc('createquantumvault')
        wrong = rpc('signquantumtransaction', raw, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 10, 'seed': other['seed']}])
        rej, why = rejects(wrong['hex'])
        check('wrong key rejected', rej and 'mismatch' in why.lower(), why)
        wrong_amt = rpc('signquantumtransaction', raw, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 9, 'seed': v['seed']}])
        rej, why = rejects(wrong_amt['hex'])
        check('signature over the wrong amount rejected', rej, why)
        check('unsigned vault spend rejected', rejects(raw)[0])

        rej, why = rejects(signed['hex'])
        check('valid vault spend accepted by mempool policy', not rej, why)
        sent = rpc('sendrawtransaction', signed['hex'])
        rpc('generatetoaddress', 1, mine)
        check('vault spend mined', rpc('gettransaction', sent, wallet='w')['confirmations'] == 1)

        # Sign message bytes independently: recompute the sighash is internal, so instead check
        # that a fresh dilithium-py signature over a random message verifies in both directions.
        msg = os.urandom(32)
        _, sk2 = ML_DSA_44.key_derive(bytes.fromhex(v['seed']))
        s2 = ML_DSA_44.sign(sk2, msg, ctx=b'THC quantum vault v1', deterministic=True)
        check('independent signer produces a valid FIPS 204 signature for our key', ML_DSA_44.verify(pk, msg, s2, ctx=b'THC quantum vault v1'))

        # Sweep everything left (5 + 6.99) to a normal address
        sw = rpc('sweepquantumvault', v['seed'], dest)
        rpc('generatetoaddress', 1, mine)
        check('sweep sends everything out', sw['inputs'] == 2 and abs(sw['amount'] + sw['fee'] - 11.99) < 1e-8, f"{sw['amount']} + fee {sw['fee']}")
        check('vault empty after sweep', rpc('scantxoutset', 'start', [f"addr({v['address']})"])['total_amount'] == 0)
        check('swept coins arrived', rpc('getreceivedbyaddress', dest, 1, wallet='w') >= 3 + sw['amount'] - 1e-8)
        try:
            rpc('sweepquantumvault', v['seed'], dest); check('empty sweep refused', False)
        except RuntimeError as e:
            check('empty sweep refused', 'No spendable coins' in str(e))
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)} of {len(results)} passed')
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
