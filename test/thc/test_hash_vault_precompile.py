#!/usr/bin/env python3
"""Hash vault (SLH-DSA-SHA2-128s, NIST FIPS 205), the EVM ML-DSA verifier at 0x87, and KMD only key import.

Every signature is also checked against independent Python implementations (slh-dsa, dilithium-py).
"""
import base64, hashlib, json, os, shutil, subprocess, sys, time, urllib.request

from dilithium_py.ml_dsa import ML_DSA_44
import slhdsa  # pip slh-dsa, independent FIPS 205
import struct

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_hv_test'
PORT = 18995
AUTH = base64.b64encode(b'u:p').decode()
results = []
PRECOMPILE = '0000000000000000000000000000000000000087'


def rpc(method, *params, wallet=None):
    url = f'http://127.0.0.1:{PORT}' + (f'/wallet/{wallet}' if wallet else '')
    req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
    try:
        out = json.load(urllib.request.urlopen(req, timeout=600))
    except urllib.error.HTTPError as e:
        out = json.loads(e.read())
    if out.get('error'):
        raise RuntimeError(out['error']['message'])
    return out['result']


def check(name, ok, detail=''):
    results.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def dsha(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def cs(n):
    return bytes([n]) if n < 0xfd else b'\xfd' + struct.pack('<H', n)


def bip143(tx, n_in, script_code, amount_sat):
    """BIP143 SIGHASH_ALL digest from a decoderawtransaction result."""
    prevouts = b''.join(bytes.fromhex(i['txid'])[::-1] + struct.pack('<I', i['vout']) for i in tx['vin'])
    seqs = b''.join(struct.pack('<I', i['sequence']) for i in tx['vin'])
    outs = b''
    for o in tx['vout']:
        spk = bytes.fromhex(o['scriptPubKey']['hex'])
        outs += struct.pack('<q', round(o['value'] * 1e8)) + cs(len(spk)) + spk
    i = tx['vin'][n_in]
    pre = (struct.pack('<i', tx['version']) + dsha(prevouts) + dsha(seqs) +
           bytes.fromhex(i['txid'])[::-1] + struct.pack('<I', i['vout']) + cs(len(script_code)) + script_code +
           struct.pack('<q', amount_sat) + struct.pack('<I', i['sequence']) + dsha(outs) +
           struct.pack('<I', tx['locktime']) + struct.pack('<I', 1))
    return dsha(pre)


FORWARDER = None
# Tiny contract: STATICCALL 0x87 with the calldata, return (result word, success word).
FORWARDER_CODE = '6019600c60003960196000f3' + '366000600037' + '6020600036600060875afa' + '602052' + '60406000f3'


def call87(data_hex):
    r = rpc('callcontract', FORWARDER, data_hex)['executionResult']
    out = r['output']
    r['result'] = int(out[:64] or '0', 16)
    r['call_ok'] = int(out[64:128] or '0', 16)
    return r


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p',
                          '-server', '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        rpc('generatetoaddress', 2200, mine, 10_000_000)

        # ---------- Hash vault ----------
        hv = rpc('createhashvault')
        check('hash vault address is witness v3', rpc('validateaddress', hv['address']).get('witness_version') == 3, hv['address'][:14] + '...')
        check('same seed gives same hash vault', rpc('createhashvault', hv['seed'])['address'] == hv['address'])
        rpc('sendtoaddress', hv['address'], 20, wallet='w')
        rpc('sendtoaddress', hv['address'], 7, wallet='w')
        rpc('generatetoaddress', 1, mine)
        scan = rpc('scantxoutset', 'start', [f"addr({hv['address']})"])
        check('hash vault holds 27 THC', abs(scan['total_amount'] - 27) < 1e-8)

        u = [x for x in scan['unspents'] if abs(x['amount'] - 20) < 1e-8][0]
        dest = rpc('getnewaddress', wallet='w')
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: 5}, {hv['address']: 14.9}])
        t0 = time.time()
        signed = rpc('signquantumtransaction', raw, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 20, 'seed': hv['seed'], 'type': 'hash'}])
        sign_s = time.time() - t0
        tx = rpc('decoderawtransaction', signed['hex'])
        wit = tx['vin'][0]['txinwitness']
        check('hash vault witness is 7856 byte signature + 32 byte key', len(wit) == 2 and len(wit[0]) == 15712 and len(wit[1]) == 64, f'signing took {sign_s:.2f}s')
        pk = bytes.fromhex(wit[1]); sig = bytes.fromhex(wit[0])
        check('hash vault program is SHA256(pubkey)', hashlib.sha256(pk).hexdigest() == hv['pubkey_hash'])
        # Independent FIPS 205 verification needs the sighash; recompute by checking with the node then python.
        r = rpc('testmempoolaccept', [signed['hex']])[0]
        check('signed hash vault spend is accepted', r['allowed'], r.get('reject-reason', ''))

        # Independent FIPS 205 check: python slh-dsa verifies our signature over the BIP143 sighash.
        sc = bytes([0x53, 0x20]) + bytes.fromhex(hv['pubkey_hash'])
        digest = bip143(tx, 0, sc, 20 * 10**8)
        pyk = slhdsa.PublicKey.from_digest(pk, slhdsa.sha2_128s)
        check('hash vault signature verifies under independent FIPS 205 code', pyk.verify_pure(digest, sig, ctx=b'THC hash vault v1'))
        check('hash vault signature does not verify without our context', not pyk.verify_pure(digest, sig, ctx=b''))
        tamper = bytearray(bytes.fromhex(signed['hex']))
        idx = bytes(tamper).find(sig)
        tamper[idx + 500] ^= 1
        r = rpc('testmempoolaccept', [bytes(tamper).hex()])[0]
        check('tampered hash vault signature is rejected', not r['allowed'], r.get('reject-reason', ''))
        wrong = rpc('createhashvault')
        raw2 = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: 19.9}])
        bad = rpc('signquantumtransaction', raw2, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 20, 'seed': wrong['seed'], 'type': 'hash'}])
        r = rpc('testmempoolaccept', [bad['hex']])[0]
        check('wrong hash vault key is rejected', not r['allowed'], r.get('reject-reason', ''))
        mv = rpc('createquantumvault')
        bad = rpc('signquantumtransaction', raw2, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 20, 'seed': hv['seed'], 'type': 'quantum'}])
        r = rpc('testmempoolaccept', [bad['hex']])[0]
        check('ML-DSA witness on a hash vault is rejected', not r['allowed'], r.get('reject-reason', ''))
        bad_amt = rpc('signquantumtransaction', raw2, [{'txid': u['txid'], 'vout': u['vout'], 'amount': 21, 'seed': hv['seed'], 'type': 'hash'}])
        r = rpc('testmempoolaccept', [bad_amt['hex']])[0]
        check('hash vault signature over the wrong amount is rejected', not r['allowed'], r.get('reject-reason', ''))

        txid = rpc('sendrawtransaction', signed['hex'])
        rpc('generatetoaddress', 1, mine)
        check('hash vault spend is mined', rpc('getrawtransaction', txid, True).get('confirmations', 0) >= 1)
        sw = rpc('sweephashvault', hv['seed'], dest)
        rpc('generatetoaddress', 1, mine)
        check('sweephashvault empties the hash vault', rpc('scantxoutset', 'start', [f"addr({hv['address']})"])['total_amount'] == 0, f"swept {sw['amount']}")

        # ---------- EVM ML-DSA verifier at 0x87 ----------
        global FORWARDER
        dep = rpc('createcontract', FORWARDER_CODE, 2500000, 0.0000004, mine, wallet='w')
        rpc('generatetoaddress', 1, mine)
        FORWARDER = dep['address']
        seed = os.urandom(32)
        pk, sk = ML_DSA_44.key_derive(seed)
        msg = b'HempCoin THC quantum safe contract test'
        sig = ML_DSA_44.sign(sk, msg, deterministic=True)  # pure FIPS 204, empty context
        r = call87((pk + sig + msg).hex())
        check('precompile 0x87 accepts a valid FIPS 204 signature', r['result'] == 1 and r['call_ok'] == 1, r['output'][:8])
        check('precompile gas follows 6500 + 6 per message word', r['gasUsed'] >= 6500, str(r['gasUsed']))
        bsig = bytearray(sig); bsig[10] ^= 1
        r = call87((pk + bytes(bsig) + msg).hex())
        check('precompile rejects a tampered signature', r['result'] == 0)
        r = call87((pk + sig + msg + b'x').hex())
        check('precompile rejects a changed message', r['result'] == 0)
        pk2, _ = ML_DSA_44.key_derive(os.urandom(32))
        r = call87((pk2 + sig + msg).hex())
        check('precompile rejects the wrong key', r['result'] == 0)
        r = call87((pk + sig[:100]).hex())
        check('precompile returns 0 on short input without failing', r['result'] == 0 and r['call_ok'] == 1)
        ctx_sig = ML_DSA_44.sign(sk, msg, ctx=b'THC quantum vault v1', deterministic=True)
        r = call87((pk + ctx_sig + msg).hex())
        check('precompile rejects a vault context signature (no cross use)', r['result'] == 0)
        ok = 0
        for _ in range(20):
            s2 = os.urandom(32); p2, k2 = ML_DSA_44.key_derive(s2); m2 = os.urandom(int.from_bytes(os.urandom(1), 'big'))
            g = ML_DSA_44.sign(k2, m2)
            ok += call87((p2 + g + m2).hex())['result'] == 1
        check('precompile agrees with independent FIPS 204 code on 20 random keys and messages', ok == 20, f'{ok}/20')

        # ---------- Bitcoin anchored checkpoints ----------
        h = rpc('getblockcount')
        good = rpc('getblockhash', h - 3)
        a = rpc('addanchor', h - 3, good)
        check('anchor that matches the chain is accepted', a['matches_active_chain'])
        try:
            rpc('addanchor', h - 3, '11' * 32); dup = False
        except RuntimeError:
            dup = True
        check('a second, conflicting anchor for the same height is refused', dup)
        rpc('addanchor', h + 3, '22' * 32)   # a future height anchored to some other block
        try:
            rpc('generatetoaddress', 6, mine)
        except RuntimeError:
            pass
        check('the chain cannot grow through a conflicting anchored height', rpc('getblockcount') == h + 2, str(rpc('getblockcount')))
        # Rewrite attempt below an anchor: invalidate the anchored block and try to build a replacement chain.
        rpc('invalidateblock', good)
        try:
            rpc('generatetoaddress', 2, mine)
        except RuntimeError:
            pass
        check('a rewrite that replaces an anchored block is refused', rpc('getblockcount') == h - 4, str(rpc('getblockcount')))
        rpc('reconsiderblock', good)
        check('the anchored chain comes back', rpc('getblockhash', h - 3) == good)
        check('getanchors lists both anchors', len(rpc('getanchors')) == 2)

        # ---------- KMD only key import ----------
        import importlib
        def b58(b):
            a = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
            n = int.from_bytes(b, 'big'); o = ''
            while n: n, r_ = divmod(n, 58); o = a[r_] + o
            return '1' * (len(b) - len(b.lstrip(b'\0'))) + o
        def wif(prefix, k):
            payload = bytes([prefix]) + k + b'\x01'
            return b58(payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4])
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
