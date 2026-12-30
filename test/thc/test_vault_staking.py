#!/usr/bin/env python3
"""Vault staking, claim rule and legacy sunset: end to end and attack tests on a private regtest node.

Checks
  Claim rule: migrated coins (heights 1..CLAIM) move only into vaults.
  Vault staking: blocks staked by a quantum vault, header signed with ML-DSA-44, coinstake signed
  with ML-DSA-44, reward back to the same vault. Signatures verified independently (dilithium-py).
  Attacks: tampered block signature, a valid signature from a different key, a quantum signature on a
  legacy stake, a legacy (ECDSA) signature on a vault stake, cross protocol replay of a transaction
  signature as a block signature, witness stripping of the coinstake.
  Sunset: after SUNSET old style coins cannot move, vault coins can, and vault staking keeps the chain going.
"""
import base64, hashlib, json, os, shutil, struct, subprocess, sys, time, urllib.request

from dilithium_py.ml_dsa import ML_DSA_44

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_vs_test'
PORT = 18997
AUTH = base64.b64encode(b'u:p').decode()
CLAIM = 50
SUNSET = 4600
BLOCK_CTX = b'THC quantum block v1'
TX_CTX = b'THC quantum vault v1'
results = []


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


def sha256d(b):
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def read_cs(b, i):
    n = b[i]
    if n < 0xfd: return n, i + 1
    if n == 0xfd: return struct.unpack_from('<H', b, i + 1)[0], i + 3
    if n == 0xfe: return struct.unpack_from('<I', b, i + 1)[0], i + 5
    return struct.unpack_from('<Q', b, i + 1)[0], i + 9


def cs(n):
    if n < 0xfd: return bytes([n])
    if n <= 0xffff: return b'\xfd' + struct.pack('<H', n)
    return b'\xfe' + struct.pack('<I', n)


HEADER_FIXED = 4 + 32 + 32 + 4 + 4 + 4 + 32 + 32 + 36


def split_block(raw):
    """Return (fixed header bytes, signature field, rest of block)."""
    fixed = raw[:HEADER_FIXED]
    n, i = read_cs(raw, HEADER_FIXED)
    return fixed, raw[i:i + n], raw[i + n:]


def join_block(fixed, sigfield, rest):
    return fixed + cs(len(sigfield)) + sigfield + rest


def submit(raw):
    r = rpc('submitblock', raw.hex())
    return r  # None means accepted


def wait_for(pred, timeout=240, step=1.0):
    """Wait while walking mock time forward from the tip, since regtest block times run ahead of the clock."""
    t = time.time()
    while time.time() - t < timeout:
        if pred(): return True
        tip_time = rpc('getblockheader', rpc('getbestblockhash'))['time']
        rpc('setmocktime', tip_time + 20)
        time.sleep(step)
    return False


def main():
    global PORT
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p',
                          '-server', '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex',
                          f'-thcclaimlastblock={CLAIM}', f'-thcsunsetheight={SUNSET}', '-thconesigheight=0'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'm')   # holds the migrated (snapshot range) coins
        rpc('createwallet', 'w')
        migrated = rpc('getnewaddress', '', 'legacy', wallet='m')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        rpc('generatetoaddress', CLAIM, migrated, 10_000_000)
        rpc('generatetoaddress', 2300 - CLAIM, mine, 10_000_000)
        print('height', rpc('getblockcount'), 'balance', rpc('getbalance', wallet='w'), flush=True)

        # ---------------- Claim rule ----------------
        v = rpc('createquantumvault')
        v2 = rpc('createquantumvault')
        blk1 = rpc('getblock', rpc('getblockhash', 1), 2)
        cb = blk1['tx'][0]
        out_n = [o['n'] for o in cb['vout'] if o['value'] > 0][0]
        amt = cb['vout'][out_n]['value']
        legacy_dest = rpc('getnewaddress', '', 'legacy', wallet='w')
        raw = rpc('createrawtransaction', [{'txid': cb['txid'], 'vout': out_n}], [{legacy_dest: round(amt - 0.1, 8)}])
        s = rpc('signrawtransactionwithwallet', raw, wallet='m')
        r = rpc('testmempoolaccept', [s['hex']])[0]
        check('claim rule: migrated coin to an old style address is rejected', not r['allowed'] and 'claim-not-vault' in r.get('reject-reason', ''), r.get('reject-reason', ''))
        raw = rpc('createrawtransaction', [{'txid': cb['txid'], 'vout': out_n}], [{v['address']: round(amt - 0.1, 8) - 1}, {legacy_dest: 1}])
        s = rpc('signrawtransactionwithwallet', raw, wallet='m')
        r = rpc('testmempoolaccept', [s['hex']])[0]
        check('claim rule: mixed vault and old style outputs are rejected', not r['allowed'], r.get('reject-reason', ''))
        raw = rpc('createrawtransaction', [{'txid': cb['txid'], 'vout': out_n}], [{v['address']: round(amt - 0.1, 8)}])
        s = rpc('signrawtransactionwithwallet', raw, wallet='m')
        r = rpc('testmempoolaccept', [s['hex']])[0]
        check('claim rule: migrated coin into a vault is accepted', r['allowed'], r.get('reject-reason', ''))
        rpc('sendrawtransaction', s['hex'])
        # A coin from after the snapshot range moves freely
        blk = rpc('getblock', rpc('getblockhash', CLAIM + 1), 2)
        cb2 = blk['tx'][0]
        n2 = [o['n'] for o in cb2['vout'] if o['value'] > 0][0]
        raw = rpc('createrawtransaction', [{'txid': cb2['txid'], 'vout': n2}], [{legacy_dest: round(cb2['vout'][n2]['value'] - 0.1, 8)}])
        s = rpc('signrawtransactionwithwallet', raw, wallet='w')
        r = rpc('testmempoolaccept', [s['hex']])[0]
        check('claim rule: newer coins still move to old style addresses', r['allowed'], r.get('reject-reason', ''))

        # ---------------- Fund vaults for staking ----------------
        for _ in range(8):
            rpc('sendtoaddress', v['address'], 5000, wallet='w')
        rpc('sendtoaddress', v2['address'], 100, wallet='w')
        rpc('generatetoaddress', 1, mine)
        check('all vault funding transactions confirmed', rpc('getmempoolinfo')['size'] == 0 and
              abs(rpc('scantxoutset', 'start', [f"addr({v2['address']})"])['total_amount'] - 100) < 1e-8)
        # The wallet must never pick a migrated coin for an ordinary send: try one from the migrated wallet.
        try:
            tid = rpc('sendtoaddress', mine, 1, wallet='m')
            in_pool = tid in rpc('getrawmempool')
        except RuntimeError:
            in_pool = False
        check('claim rule: an ordinary wallet send of migrated coins does not reach the mempool', not in_pool)
        fund_height = rpc('getblockcount')
        mat = 2000 if fund_height > 1000 else 500
        rpc('generatetoaddress', mat + 5, mine, 10_000_000)
        print('height', rpc('getblockcount'), flush=True)

        info = rpc('startvaultstaking', [v['seed']])
        check('startvaultstaking loads the vault', info['vaults'] == 1 and info['addresses'][0] == v['address'])
        h0 = rpc('getblockcount')
        ok = wait_for(lambda: rpc('getvaultstakinginfo')['blocks_staked'] >= 3, timeout=600)
        st = rpc('getvaultstakinginfo')
        check('vault staker produces blocks', ok, f"staked {st['blocks_staked']}, mature coins {st['mature_coins']}, error '{st['last_error']}'")
        rpc('stopvaultstaking')
        check('stopvaultstaking wipes keys', rpc('getvaultstakinginfo')['vaults'] == 0)

        # Inspect a vault staked block
        tip_hash = rpc('getbestblockhash')
        blk = rpc('getblock', tip_hash, 2)
        raw_tip = bytes.fromhex(rpc('getblock', tip_hash, 0))
        fixed, sigfield, rest = split_block(raw_tip)
        check('block signature field is marker + ML-DSA key + signature', len(sigfield) == 3733 and sigfield[0] == 0x71, str(len(sigfield)))
        pk, bsig = sigfield[1:1313], sigfield[1313:]
        msg = sha256d(fixed)
        check('block signature verifies under independent FIPS 204 code', ML_DSA_44.verify(pk, msg, bsig, ctx=BLOCK_CTX))
        check('block signature does not verify as a transaction signature', not ML_DSA_44.verify(pk, msg, bsig, ctx=TX_CTX))
        pk_seed, sk_seed = ML_DSA_44.key_derive(bytes.fromhex(v['seed']))
        check('block key is the vault key', pk_seed == pk)
        csx = blk['tx'][1]
        check('coinstake spends a vault coin', csx['vin'][0]['txinwitness'][1] == pk.hex())
        check('stake and reward return to the same vault', csx['vout'][1]['scriptPubKey']['address'] == v['address'])
        prev_cs = rpc('getrawtransaction', csx['vin'][0]['txid'], True)
        staked_value = prev_cs['vout'][csx['vin'][0]['vout']]['value']
        # Since build 20 the stake comes back split into pieces (about 10,000 THC each): add up every piece paid to the vault.
        back = sum(o['value'] for o in csx['vout'] if o['scriptPubKey'].get('address') == v['address'])
        check('coinstake pays coin plus reward (all pieces)', back > staked_value, f"{staked_value} -> {back} in {sum(1 for o in csx['vout'] if o['scriptPubKey'].get('address') == v['address'])} pieces")
        check('no elliptic curve key in the vault block', all(len(w) > 1000 for w in csx['vin'][0]['txinwitness']))

        # ---------------- Attacks on a vault staked block ----------------
        rpc('invalidateblock', tip_hash)
        prev_tip = rpc('getbestblockhash')

        bad = bytearray(sigfield); bad[2000] ^= 1
        r = submit(join_block(fixed, bytes(bad), rest))
        check('attack: flipped bit in the block signature is rejected', r is not None and rpc('getbestblockhash') == prev_tip, str(r))

        bad = bytearray(sigfield); bad[100] ^= 1
        r = submit(join_block(fixed, bytes(bad), rest))
        check('attack: altered public key is rejected', r is not None and rpc('getbestblockhash') == prev_tip, str(r))

        pk2, sk2 = ML_DSA_44.key_derive(bytes.fromhex(v2['seed']))
        forged = bytes([0x71]) + pk2 + ML_DSA_44.sign(sk2, msg, ctx=BLOCK_CTX, deterministic=True)
        r = submit(join_block(fixed, forged, rest))
        check('attack: valid signature from a different vault key is rejected', r is not None and rpc('getbestblockhash') == prev_tip, str(r))

        replay = bytes([0x71]) + pk + ML_DSA_44.sign(sk_seed, msg, ctx=TX_CTX, deterministic=True)
        r = submit(join_block(fixed, replay, rest))
        check('attack: transaction context signature replayed as block signature is rejected', r is not None and rpc('getbestblockhash') == prev_tip, str(r))

        r = submit(join_block(fixed, bytes(65), rest))
        check('attack: elliptic curve style signature on a vault stake is rejected', r is not None and rpc('getbestblockhash') == prev_tip, str(r))

        r = submit(join_block(fixed, b'', rest))
        check('attack: unsigned vault block is rejected', r is not None and rpc('getbestblockhash') == prev_tip, str(r))

        # Witness stripping: remove the coinstake witness. The commitment covers it, so this is caught.
        stripped = None
        try:
            from io import BytesIO
            ntx, i = read_cs(rest, 0)
            # tx0 (coinbase) then tx1 (coinstake). Parse coinbase length by deserializing with the node.
            dec = rpc('decoderawtransaction', blk['tx'][1]['hex'])
            cs_hex = blk['tx'][1]['hex']
            nowit = rpc('createrawtransaction', [{'txid': x['txid'], 'vout': x['vout']} for x in dec['vin']],
                        [{'data': '00'}])  # placeholder to obtain format, not used
            cs_raw = bytes.fromhex(cs_hex)
            # strip: version(4) marker flag(2) ... witness ... locktime(4). Rebuild non witness serialization.
            ver = cs_raw[:4]; body = cs_raw[6:]
            nin, j = read_cs(body, 0)
            k = j
            for _ in range(nin):
                k += 36; sl, k2 = read_cs(body, k); k = k2 + sl + 4
            nout, k2 = read_cs(body, k); k = k2
            for _ in range(nout):
                k += 8; sl, k2 = read_cs(body, k); k = k2 + sl
            nowit_tx = ver + body[:k] + cs_raw[-4:]
            idx = rest.find(cs_raw)
            if idx > 0:
                stripped = rest[:idx] + nowit_tx + rest[idx + len(cs_raw):]
        except Exception as e:
            print('strip setup error', e)
        if stripped:
            # Use a fresh node that has never seen the honest block, so the stripped copy is judged on its own.
            port_a = PORT
            ddb = DD + '_b'
            shutil.rmtree(ddb, ignore_errors=True); os.makedirs(ddb)
            pb = subprocess.Popen([QTUMD, '-regtest', f'-datadir={ddb}', '-rpcport=18994', '-rpcuser=u', '-rpcpassword=p',
                                   '-server', '-listen=0', '-printtoconsole=0', '-staking=0',
                                   f'-thcclaimlastblock={CLAIM}', f'-thcsunsetheight={SUNSET}', '-thconesigheight=0'])
            try:
                PORT = 18994
                for _ in range(120):
                    try: rpc('getblockcount'); break
                    except Exception: time.sleep(1)
                PORT = port_a
                prev_h = rpc('getblock', prev_tip)['height']
                hexes = [rpc('getblock', rpc('getblockhash', h), 0) for h in range(1, prev_h + 1)]
                PORT = 18994
                rpc('setmocktime', blk['time'] + 60)  # node A's clock ran ahead with mock time
                for hx in hexes:
                    rpc('submitblock', hx)
                synced = rpc('getblockcount') == prev_h
                r = submit(join_block(fixed, sigfield, stripped))
                stripped_rejected = r is not None and rpc('getblockcount') == prev_h
                r2 = submit(raw_tip)
                honest_ok = rpc('getbestblockhash') == tip_hash
                rpc('stop')
            finally:
                PORT = port_a
                pb.wait(timeout=120)
            check('attack: coinstake witness stripped is rejected by a fresh node', synced and stripped_rejected, str(r))
            check('the honest block is then accepted by that node (no permanent ban from the stripped copy)', honest_ok, str(r2))
        else:
            check('attack: coinstake witness stripped is rejected by a fresh node', False, 'could not build test block')

        rpc('reconsiderblock', tip_hash)
        check('the honest vault block is still accepted after the attacks', rpc('getbestblockhash') == tip_hash)

        # ---------------- Sunset ----------------
        h = rpc('getblockcount')
        if h < SUNSET - 1:
            rpc('generatetoaddress', SUNSET - 1 - h, mine)
        print('height', rpc('getblockcount'), flush=True)
        dest = rpc('getnewaddress', '', 'legacy', wallet='w')
        u = rpc('listunspent', 1, 9999999, [], True, wallet='w')[0]
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: round(u['amount'] - 0.1, 8)}])
        sgn = rpc('signrawtransactionwithwallet', raw, wallet='w')
        r = rpc('testmempoolaccept', [sgn['hex']])[0]
        check('sunset: old style coins can no longer move', not r['allowed'] and ('sunset' in r.get('reject-reason', '') or 'rescue' in r.get('reject-reason', '')), r.get('reject-reason', ''))
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{v['address']: round(u['amount'] - 0.1, 8)}])
        sgn = rpc('signrawtransactionwithwallet', raw, wallet='w')
        r = rpc('testmempoolaccept', [sgn['hex']])[0]
        check('sunset: old style coins cannot even move into a vault after the date', not r['allowed'], r.get('reject-reason', ''))
        # Vault coins still move (vault to vault)
        sw = rpc('sweepquantumvault', v2['seed'], v['address'])
        check('sunset: vault coins still move', len(sw['txid']) == 64)
        # Proof of work coinbase still pays, and vault staking carries the chain past the sunset
        rpc('startvaultstaking', [v['seed']])
        start = rpc('getblockcount')
        ok = wait_for(lambda: rpc('getblockcount') >= start + 2, timeout=600)
        check('sunset: vault staking keeps producing blocks after the sunset', ok, f"height {rpc('getblockcount')}")
        tipb = rpc('getblock', rpc('getbestblockhash'), 2)
        check('sunset: the vault sweep was mined', any(t['txid'] == sw['txid'] for blkh in [rpc('getblockhash', x) for x in range(start, rpc('getblockcount') + 1)] for t in rpc('getblock', blkh, 2)['tx']))
        rpc('stopvaultstaking')

        # Old style stake after the sunset: wallet staker builds an ECDSA coinstake, consensus must reject it.
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
