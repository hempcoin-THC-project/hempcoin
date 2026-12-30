#!/usr/bin/env python3
"""One signature per block: end to end and attack tests on a private regtest node.

From the start height a thc1z vault coinstake carries no signature of its own. The block's ML-DSA-44 signature
already covers the coinstake (header -> merkle root -> coinstake txid), so the second signature is dropped.

Checks
  Before the start height staked blocks carry the coinstake signature; from it they do not.
  A one signature block is about 3.7 KB smaller and its header signature verifies under independent FIPS 204 code.
  A fresh signature on an unchanged block is accepted (proves the hand built blocks below are well formed).
  Attacks: an unsigned coinstake before the start height; an unsigned coinstake whose header is signed by a
  different vault; a changed coinstake output under the original header signature; a coinstake input that is
  not the vault coin the header key names.
"""
import base64, hashlib, json, os, shutil, struct, subprocess, sys, time, urllib.request

from dilithium_py.ml_dsa import ML_DSA_44

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_onesig_test'
PORT = 18995
AUTH = base64.b64encode(b'u:p').decode()
CLAIM = 50
BLOCK_CTX = b'THC quantum block v1'
STAKE_START = 2300 + 1 + 2005   # height when vault staking begins below
ONE_SIG = STAKE_START + 4       # a few two signature blocks first, then the rule starts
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
    results.append((name, bool(ok)))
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


# ---------------- Minimal block and transaction codec ----------------
def parse_tx(b, i):
    tx = {'version': b[i:i + 4]}; i += 4
    seg = b[i] == 0 and b[i + 1] == 1
    if seg: i += 2
    n, i = read_cs(b, i); tx['vin'] = []
    for _ in range(n):
        prev = b[i:i + 36]; i += 36
        l, i = read_cs(b, i); script = b[i:i + l]; i += l
        seq = b[i:i + 4]; i += 4
        tx['vin'].append({'prev': prev, 'script': script, 'seq': seq, 'wit': []})
    n, i = read_cs(b, i); tx['vout'] = []
    for _ in range(n):
        val = b[i:i + 8]; i += 8
        l, i = read_cs(b, i); spk = b[i:i + l]; i += l
        tx['vout'].append({'val': val, 'spk': spk})
    if seg:
        for vin in tx['vin']:
            k, i = read_cs(b, i)
            for _ in range(k):
                l, i = read_cs(b, i); vin['wit'].append(b[i:i + l]); i += l
    tx['lock'] = b[i:i + 4]; i += 4
    return tx, i


def ser_tx(tx, witness=True):
    has_wit = witness and any(v['wit'] for v in tx['vin'])
    out = tx['version'] + (b'\x00\x01' if has_wit else b'')
    out += cs(len(tx['vin']))
    for v in tx['vin']:
        out += v['prev'] + cs(len(v['script'])) + v['script'] + v['seq']
    out += cs(len(tx['vout']))
    for o in tx['vout']:
        out += o['val'] + cs(len(o['spk'])) + o['spk']
    if has_wit:
        for v in tx['vin']:
            out += cs(len(v['wit'])) + b''.join(cs(len(w)) + w for w in v['wit'])
    return out + tx['lock']


def parse_block(raw):
    fixed = raw[:HEADER_FIXED]
    n, i = read_cs(raw, HEADER_FIXED)
    sigfield = raw[i:i + n]; i += n
    k, i = read_cs(raw, i)
    txs = []
    for _ in range(k):
        tx, i = parse_tx(raw, i); txs.append(tx)
    return fixed, sigfield, txs, raw[i:]


def merkle(leaves):
    if not leaves: return b'\x00' * 32
    while len(leaves) > 1:
        if len(leaves) % 2: leaves.append(leaves[-1])
        leaves = [sha256d(leaves[j] + leaves[j + 1]) for j in range(0, len(leaves), 2)]
    return leaves[0]


def build_block(fixed, txs, tail, seckey, pubkey, marker=0x71):
    """Recompute the witness commitment (staked block rule: an unsigned coinstake leaf is zero), the merkle root,
    and a fresh ML-DSA-44 header signature."""
    leaves = [b'\x00' * 32]
    cs_wit = txs[1]['vin'][0]['wit'] if txs[1]['vin'] else []
    leaves.append(sha256d(ser_tx(txs[1])) if any(v['wit'] for v in txs[1]['vin']) else b'\x00' * 32)
    leaves += [sha256d(ser_tx(t)) for t in txs[2:]]
    nonce = txs[0]['vin'][0]['wit'][0]
    commit = sha256d(merkle(leaves) + nonce)
    for o in txs[0]['vout']:
        if len(o['spk']) >= 38 and o['spk'][:6] == bytes([0x6a, 0x24, 0xaa, 0x21, 0xa9, 0xed]):
            o['spk'] = o['spk'][:6] + commit + o['spk'][38:]
    root = merkle([sha256d(ser_tx(t, witness=False)) for t in txs])
    fixed = fixed[:36] + root + fixed[68:]
    sig = ML_DSA_44.sign(seckey, sha256d(fixed), ctx=BLOCK_CTX)
    field = bytes([marker]) + pubkey + sig
    return fixed + cs(len(field)) + field + cs(len(txs)) + b''.join(ser_tx(t) for t in txs) + tail


def submit(raw):
    return rpc('submitblock', raw.hex())


def wait_for(pred, timeout=600, step=1.0):
    t = time.time()
    while time.time() - t < timeout:
        if pred(): return True
        tip_time = rpc('getblockheader', rpc('getbestblockhash'))['time']
        rpc('setmocktime', tip_time + 20)
        time.sleep(step)
    return False


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p',
                          '-server', '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex',
                          f'-thcclaimlastblock={CLAIM}', f'-thconesigheight={ONE_SIG}', '-stakesplittarget=0'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')
        rpc('generatetoaddress', 2300, mine, 10_000_000)
        v = rpc('createquantumvault')
        v2 = rpc('createquantumvault')
        for _ in range(8):
            rpc('sendtoaddress', v['address'], 5000, wallet='w')
        rpc('sendtoaddress', v2['address'], 5000, wallet='w')
        rpc('generatetoaddress', 1, mine)
        rpc('generatetoaddress', 2005, mine, 10_000_000)
        check('setup reaches the staking start height', rpc('getblockcount') == STAKE_START, str(rpc('getblockcount')))

        rpc('startvaultstaking', [v['seed']])
        ok = wait_for(lambda: rpc('getblockcount') >= ONE_SIG + 3)
        st = rpc('getvaultstakinginfo')
        rpc('stopvaultstaking')
        check('vault staker keeps making blocks across the start height', ok, f"tip {rpc('getblockcount')}, error '{st['last_error']}'")

        pk, sk = ML_DSA_44.key_derive(bytes.fromhex(v['seed']))
        pk2, sk2 = ML_DSA_44.key_derive(bytes.fromhex(v2['seed']))
        sizes = {}
        for h in range(STAKE_START + 1, rpc('getblockcount') + 1):
            b = rpc('getblock', rpc('getblockhash', h), 2)
            wit = b['tx'][1]['vin'][0].get('txinwitness', [])
            if h < ONE_SIG:
                check(f'block {h} (before the start) carries the coinstake signature', len(wit) == 2 and wit[1] == pk.hex())
            else:
                check(f'block {h} (from the start) has an unsigned coinstake', wit == [])
            sizes.setdefault(h >= ONE_SIG, []).append(b['size'])
        saved = min(sizes[False]) - max(sizes[True])
        check('a one signature block is about 3.7 KB smaller', 3600 <= saved <= 3800, f'{saved} bytes saved')

        tip_hash = rpc('getbestblockhash')
        raw = bytes.fromhex(rpc('getblock', tip_hash, 0))
        fixed, sigfield, txs, tail = parse_block(raw)
        check('header signature field is still marker + key + signature', len(sigfield) == 3733 and sigfield[0] == 0x71)
        check('header signature verifies under independent FIPS 204 code',
              ML_DSA_44.verify(sigfield[1:1313], sha256d(fixed), sigfield[1313:], ctx=BLOCK_CTX))
        root = merkle([sha256d(ser_tx(t, witness=False)) for t in txs])
        check('independent merkle root matches, so the signature covers the coinstake', root == fixed[36:68])

        # ---- Control: same block, fresh header signature (new block hash) is accepted ----
        rpc('invalidateblock', tip_hash)
        parent = rpc('getbestblockhash')
        f2, s2, t2, tl2 = parse_block(raw)
        good = build_block(f2, t2, tl2, sk, pk)
        r = submit(good)
        check('control: rebuilt block with a fresh signature is accepted', r is None and rpc('getbestblockhash') != parent, str(r))
        rpc('invalidateblock', rpc('getbestblockhash'))

        # ---- Attack: header signed by another vault over an unsigned coinstake spending vault v ----
        f2, s2, t2, tl2 = parse_block(raw)
        r = submit(build_block(f2, t2, tl2, sk2, pk2))
        check('attack: unsigned coinstake under a different vault key is rejected', r is not None and rpc('getbestblockhash') == parent, str(r))

        # ---- Attack: change the coinstake payout but keep the original header signature ----
        f2, s2, t2, tl2 = parse_block(raw)
        t2[1]['vout'][1]['spk'] = bytes([0x52, 0x20]) + hashlib.sha256(pk2).digest()
        raw_bad = f2 + cs(len(s2)) + s2 + cs(len(t2)) + b''.join(ser_tx(t) for t in t2) + tl2
        r = submit(raw_bad)
        check('attack: redirected payout under the original signature is rejected', r is not None and rpc('getbestblockhash') == parent, str(r))

        # ---- Attack: unsigned coinstake before the start height ----
        pre_hash = rpc('getblockhash', ONE_SIG - 1)
        pre_raw = bytes.fromhex(rpc('getblock', pre_hash, 0))
        rpc('invalidateblock', pre_hash)
        pre_parent = rpc('getbestblockhash')
        f2, s2, t2, tl2 = parse_block(pre_raw)
        t2[1]['vin'][0]['wit'] = []
        r = submit(build_block(f2, t2, tl2, sk, pk))
        check('attack: unsigned coinstake before the start height is rejected', r is not None and rpc('getbestblockhash') == pre_parent, str(r))
        # And the same block with its signature (fresh header signature) is fine
        f2, s2, t2, tl2 = parse_block(pre_raw)
        r = submit(build_block(f2, t2, tl2, sk, pk))
        check('control: the signed version of that block is accepted', r is None and rpc('getbestblockhash') != pre_parent, str(r))
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
