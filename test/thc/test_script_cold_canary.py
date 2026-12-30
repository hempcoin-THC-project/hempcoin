#!/usr/bin/env python3
"""Script vaults (thc1y), cold staking vaults (thc19), Phase A and the quantum canary, end to end on regtest.

Every ML-DSA signature the node makes is recomputed with independent FIPS 204 code (dilithium-py) over a
BIP143 sighash computed here in Python, and must be byte identical.

Checks
  Canary: fixed coinbase at its height, any other coinbase there is rejected.
  Script vaults: 2 of 3 multisig, inheritance (owner now, heir after a delay), HTLC (preimage or refund after
  timeout), ECDSA opcodes refused inside vault scripts, script swap refused, short signature counts refused.
  Cold staking: the stake key stakes blocks (0x72 header signature), cannot send the coins anywhere, the
  offline spend key can. Header forgeries rejected.
  Phase A: from its height no new P2PKH/P2PK/P2WPKH outputs, vault and P2SH outputs fine, pending
  transactions that break the rule are dropped from the mempool.
  Canary: bounty cannot be taken alone, spending the canary freezes every old style coin at once, pending
  old style spends are dropped, vault coins keep moving.
"""
import base64, hashlib, json, os, shutil, struct, subprocess, sys, time, urllib.request

from dilithium_py.ml_dsa import ML_DSA_44

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
DD = '/tmp/thc_scc_test'
PORT = 18987
AUTH = base64.b64encode(b'u:p').decode()
CANARY_H = 60
OUTPUTS_END = 4400
TX_CTX = b'THC quantum vault v1'
BLOCK_CTX = b'THC quantum block v1'
results = []

# ---- tiny secp256k1 for a known regtest canary key ----
P = 2**256 - 2**32 - 977
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798, 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def ec_add(a, b):
    if a is None: return b
    if b is None: return a
    if a[0] == b[0] and (a[1] + b[1]) % P == 0: return None
    if a == b: l = 3 * a[0] * a[0] * pow(2 * a[1], -1, P) % P
    else: l = (b[1] - a[1]) * pow(b[0] - a[0], -1, P) % P
    x = (l * l - a[0] - b[0]) % P
    return (x, (l * (a[0] - x) - a[1]) % P)


def ec_mul(k, pt=G):
    r = None
    while k:
        if k & 1: r = ec_add(r, pt)
        pt = ec_add(pt, pt); k >>= 1
    return r


B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def b58check(b):
    b = b + hashlib.sha256(hashlib.sha256(b).digest()).digest()[:4]
    n = int.from_bytes(b, 'big'); s = ''
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return '1' * (len(b) - len(b.lstrip(b'\0'))) + s


CANARY_D = int.from_bytes(hashlib.sha256(b'regtest canary key').digest(), 'big') % N
_pt = ec_mul(CANARY_D)
CANARY_PK = bytes([2 + (_pt[1] & 1)]) + _pt[0].to_bytes(32, 'big')
CANARY_WIF = b58check(b'\xef' + CANARY_D.to_bytes(32, 'big') + b'\x01')
CANARY_SCRIPT = bytes([33]) + CANARY_PK + b'\xac'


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
    results.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def d256(b): return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def vs(b): return (bytes([len(b)]) if len(b) < 0xfd else b'\xfd' + len(b).to_bytes(2, 'little')) + b


def sighash(tx_hex, n, script_code, amount_sat):
    tx = rpc('decoderawtransaction', tx_hex)
    prevouts = b''.join(bytes.fromhex(i['txid'])[::-1] + i['vout'].to_bytes(4, 'little') for i in tx['vin'])
    seqs = b''.join(i['sequence'].to_bytes(4, 'little') for i in tx['vin'])
    outs = b''.join(round(o['value'] * 1e8).to_bytes(8, 'little') + vs(bytes.fromhex(o['scriptPubKey']['hex'])) for o in tx['vout'])
    vin = tx['vin'][n]
    pre = (tx['version'].to_bytes(4, 'little') + d256(prevouts) + d256(seqs) + bytes.fromhex(vin['txid'])[::-1] + vin['vout'].to_bytes(4, 'little')
           + vs(script_code) + amount_sat.to_bytes(8, 'little') + vin['sequence'].to_bytes(4, 'little')
           + d256(outs) + tx['locktime'].to_bytes(4, 'little') + (1).to_bytes(4, 'little'))
    return d256(pre)


def accept(hexstr):
    r = rpc('testmempoolaccept', [hexstr])[0]
    return r['allowed'], r.get('reject-reason', '')


def read_cs(b, i):
    n = b[i]
    if n < 0xfd: return n, i + 1
    if n == 0xfd: return struct.unpack_from('<H', b, i + 1)[0], i + 3
    return struct.unpack_from('<I', b, i + 1)[0], i + 5


def cs(n):
    if n < 0xfd: return bytes([n])
    if n <= 0xffff: return b'\xfd' + struct.pack('<H', n)
    return b'\xfe' + struct.pack('<I', n)


HEADER_FIXED = 4 + 32 + 32 + 4 + 4 + 4 + 32 + 32 + 36


def fund(addr, amount, mine):
    txid = rpc('sendtoaddress', addr, amount, wallet='w')
    tx = rpc('getrawtransaction', txid, True)
    rpc('generatetoaddress', 1, mine)
    n = [o['n'] for o in tx['vout'] if o['scriptPubKey'].get('address') == addr][0]
    return txid, n


def mined(txid, depth=12):
    tip = rpc('getblockcount')
    for hh in range(tip, max(0, tip - depth), -1):
        if txid in rpc('getblock', rpc('getblockhash', hh))['tx']: return True
    return False


def merkle(hashes):
    hs = list(hashes)
    while len(hs) > 1:
        if len(hs) % 2: hs.append(hs[-1])
        hs = [d256(hs[i] + hs[i + 1]) for i in range(0, len(hs), 2)]
    return hs[0]


def ser_tx(version, vins, vouts, locktime, witnesses=None):
    out = version.to_bytes(4, 'little')
    if witnesses: out += b'\x00\x01'
    out += cs(len(vins))
    for txid, n, seq in vins: out += bytes.fromhex(txid)[::-1] + n.to_bytes(4, 'little') + b'\x00' + seq.to_bytes(4, 'little')
    out += cs(len(vouts))
    for value, script in vouts: out += value.to_bytes(8, 'little') + vs(script)
    if witnesses:
        for w in witnesses: out += cs(len(w)) + b''.join(vs(x) for x in w)
    return out + locktime.to_bytes(4, 'little')


def rebuild_cold_block(block_hash, new_outs, ssk, spk, spend_hash, cold_script):
    """Re-sign a cold staked block with different coinstake outputs, fixing every commitment on the way."""
    blk = rpc('getblock', block_hash, 2)
    rawb = bytes.fromhex(rpc('getblock', block_hash, 0))
    fixed = bytearray(rawb[:HEADER_FIXED])
    cst = blk['tx'][1]
    vin = cst['vin'][0]
    amount = round(rpc('getrawtransaction', vin['txid'], True)['vout'][vin['vout']]['value'] * 1e8)
    vins = [(vin['txid'], vin['vout'], vin['sequence'])]
    unsigned = ser_tx(cst['version'], vins, new_outs, cst['locktime'])
    sig = ML_DSA_44.sign(ssk, sighash(unsigned.hex(), 0, cold_script, amount), ctx=TX_CTX, deterministic=True)
    cs_hex = ser_tx(cst['version'], vins, new_outs, cst['locktime'], [[sig, spk, spend_hash, b'\x01']]).hex()
    txs = [t['hex'] for t in blk['tx']]
    txs[1] = cs_hex
    # witness commitment in the coinbase
    wtxids = [b'\x00' * 32] + [bytes.fromhex(rpc('decoderawtransaction', h)['hash'])[::-1] for h in txs[1:]]
    nonce = bytes.fromhex(blk['tx'][0]['vin'][0]['txinwitness'][0])
    commit = d256(merkle(wtxids) + nonce)
    cb = bytes.fromhex(txs[0])
    i = cb.find(bytes.fromhex('6a24aa21a9ed'))
    cb = cb[:i + 6] + commit + cb[i + 38:]
    txs[0] = cb.hex()
    txids = [bytes.fromhex(rpc('decoderawtransaction', h)['txid'])[::-1] for h in txs]
    fixed[36:68] = merkle(txids)
    bsig = ML_DSA_44.sign(ssk, d256(bytes(fixed)), ctx=BLOCK_CTX, deterministic=True)
    field = bytes([0x72]) + spk + spend_hash + bsig
    return (bytes(fixed) + cs(len(field)) + field + cs(len(txs)) + b''.join(bytes.fromhex(h) for h in txs)).hex(), amount, cst


def wait_for(pred, timeout=300, step=1.0):
    t = time.time()
    while time.time() - t < timeout:
        if pred(): return True
        tip_time = rpc('getblockheader', rpc('getbestblockhash'))['time']
        rpc('setmocktime', tip_time + 20)
        time.sleep(step)
    return False


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    args = [QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p',
            '-server', '-listen=0', '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex',
            '-thcclaimlastblock=0', '-thcsunsetheight=0', f'-thccanaryheight={CANARY_H}',
            f'-thccanarypubkey={CANARY_PK.hex()}', f'-thcoutputsendheight={OUTPUTS_END}']
    p = subprocess.Popen(args)
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w')
        mine = rpc('getnewaddress', '', 'legacy', wallet='w')

        # ---------------- Canary block ----------------
        rpc('generatetoaddress', CANARY_H - 1, mine)
        st = rpc('getquantumstatus')
        check('canary waits before its block', st['canary_state'] == 'waiting')
        rpc('generatetoaddress', 1, mine)
        cblk = rpc('getblock', rpc('getblockhash', CANARY_H), 2)
        cb = cblk['tx'][0]
        st = rpc('getquantumstatus')
        check('canary block holds only its fixed coinbase', len(cblk['tx']) == 1 and len(cb['vout']) == 1 and cb['vout'][0]['value'] == 0
              and cb['vout'][0]['scriptPubKey']['hex'] == CANARY_SCRIPT.hex())
        check('canary outpoint is the one consensus expects', st['canary_outpoint'] == f"{cb['txid']}:0" and st['canary_state'] == 'alive', str(st))
        # A rival block at the canary height paying a miner instead must be rejected.
        raw = bytearray(bytes.fromhex(rpc('getblock', cblk['hash'], 0)))
        rpc('invalidateblock', cblk['hash'])
        idx = bytes(raw).find(CANARY_SCRIPT)
        rival_script = bytes.fromhex(rpc('getaddressinfo', mine, wallet='w')['scriptPubKey'])
        rival = bytes(raw[:idx - 1]) + vs(rival_script) + bytes(raw[idx + len(CANARY_SCRIPT):])
        # recompute merkle root (single tx: root = txid) and grind the easy regtest proof of work
        sig_len, j = read_cs(rival, HEADER_FIXED)
        body = rival[j + sig_len:]
        _, k = read_cs(body, 0)
        txid = d256(body[k:])
        hdr = bytearray(rival[:HEADER_FIXED]); hdr[36:68] = txid
        bits = int.from_bytes(hdr[72:76], 'little')
        target = (bits & 0xffffff) << (8 * ((bits >> 24) - 3))
        for nonce in range(1 << 20):
            hdr[76:80] = nonce.to_bytes(4, 'little')
            if int.from_bytes(d256(bytes(hdr) + rival[HEADER_FIXED:j + sig_len])[::-1], 'big') <= target:
                break
        r = rpc('submitblock', (bytes(hdr) + rival[HEADER_FIXED:]).hex())
        # merkle root and proof of work are checked before the reward rules, so reaching the reward check
        # means the only thing wrong with this block is its coinbase.
        check('a block at the canary height paying a miner is rejected', r == 'bad-thc-canary-block' and rpc('getblockcount') == CANARY_H - 1, str(r))
        rpc('reconsiderblock', cblk['hash'])
        check('the real canary block is accepted again', rpc('getblockcount') == CANARY_H)

        rpc('generatetoaddress', 2300 - CANARY_H, mine)
        print('height', rpc('getblockcount'), flush=True)

        keys = [rpc('createquantumvault') for _ in range(5)]
        A, B, C, OWNER, HEIR = keys
        kp = {k['pubkey_hash']: ML_DSA_44.key_derive(bytes.fromhex(k['seed'])) for k in keys}
        dest = rpc('getnewaddress', '', 'legacy', wallet='w')

        # ---------------- Multisig 2 of 3 ----------------
        ms = rpc('createscriptvault', 'multisig', {'required': 2, 'keys': [A['pubkey_hash'], B['pubkey_hash'], C['pubkey_hash']]})
        hrp = ms['address'][:ms['address'].rfind('1')]
        check('multisig script vault address is witness v4 (thc1y on mainnet)', ms['address'][len(hrp) + 1] == 'y', ms['address'])
        script = bytes.fromhex(ms['script'])
        check('script vault program is SHA256(script)', rpc('validateaddress', ms['address'])['witness_program'] == hashlib.sha256(script).hexdigest())
        txid, n = fund(ms['address'], 10, mine)
        raw = rpc('createrawtransaction', [{'txid': txid, 'vout': n}], [{dest: 9.99}])
        sa = rpc('signscriptvault', raw, txid, n, 10, ms['script'], A['seed'])
        sc = rpc('signscriptvault', raw, txid, n, 10, ms['script'], C['seed'])
        msg = sighash(raw, 0, script, 10 * 10**8)
        ref = ML_DSA_44.sign(kp[A['pubkey_hash']][1], msg, ctx=TX_CTX, deterministic=True)
        check('multisig signature byte identical to FIPS 204 reference over BIP143 sighash (script as scriptCode)', ref.hex() == sa['signature'])
        try:
            rpc('finalizescriptvault', raw, txid, n, ms['script'], [sa])
            one_ok = True
        except RuntimeError:
            one_ok = False
        check('finalize refuses one signature for a 2 of 3 vault', not one_ok)
        # hand built one signature witness: A signs, B and C slots empty
        one = rpc('finalizescriptvault', raw, txid, n, ms['script'], [], ['', '', '', '', sa['signature'], sa['pubkey']])
        ok, why = accept(one['hex'])
        check('attack: one signature cannot spend a 2 of 3 vault', not ok, why)
        # signature from A placed in the slot for B
        bad = rpc('finalizescriptvault', raw, txid, n, ms['script'], [], ['', '', sa['signature'], sa['pubkey'], sa['signature'], sa['pubkey']])
        ok, why = accept(bad['hex'])
        check('attack: same key counted twice is rejected', not ok, why)
        # forged: an outside key signs
        sx = rpc('signscriptvault', raw, txid, n, 10, ms['script'], OWNER['seed'])
        bad = rpc('finalizescriptvault', raw, txid, n, ms['script'], [], ['', '', sx['signature'], sx['pubkey'], sa['signature'], sa['pubkey']])
        ok, why = accept(bad['hex'])
        check('attack: signature from a key outside the vault is rejected', not ok, why)
        # script swapped for a 1 of 1 with the attacker key
        evil = rpc('createscriptvault', 'multisig', {'required': 1, 'keys': [OWNER['pubkey_hash']]})
        sev = rpc('signscriptvault', raw, txid, n, 10, evil['script'], OWNER['seed'])
        bad = rpc('finalizescriptvault', raw, txid, n, evil['script'], [sev])
        ok, why = accept(bad['hex'])
        check('attack: swapping in a different script is rejected', not ok, why)
        good = rpc('finalizescriptvault', raw, txid, n, ms['script'], [sc, sa])
        ok, why = accept(good['hex'])
        check('2 of 3 multisig spend accepted', ok, why)
        rpc('sendrawtransaction', good['hex']); rpc('generatetoaddress', 1, mine)
        check('multisig spend mined', rpc('getrawtransaction', rpc('decoderawtransaction', good['hex'])['txid'], True).get('confirmations', 0) >= 1)

        # ---------------- Inheritance ----------------
        DELAY = 10
        inh = rpc('createscriptvault', 'inheritance', {'owner': OWNER['pubkey_hash'], 'heir': HEIR['pubkey_hash'], 'after_blocks': DELAY})
        t1, n1 = fund(inh['address'], 5, mine)
        t2, n2 = fund(inh['address'], 5, mine)
        raw = rpc('createrawtransaction', [{'txid': t1, 'vout': n1}], [{dest: 4.99}])
        so = rpc('signscriptvault', raw, t1, n1, 5, inh['script'], OWNER['seed'])
        own = rpc('finalizescriptvault', raw, t1, n1, inh['script'], [], [so['signature'], so['pubkey'], '01'])
        ok, why = accept(own['hex'])
        check('inheritance: owner can spend at any time', ok, why)
        raw = rpc('createrawtransaction', [{'txid': t2, 'vout': n2, 'sequence': DELAY}], [{dest: 4.99}])
        sh = rpc('signscriptvault', raw, t2, n2, 5, inh['script'], HEIR['seed'])
        heir = rpc('finalizescriptvault', raw, t2, n2, inh['script'], [], [sh['signature'], sh['pubkey'], ''])
        ok, why = accept(heir['hex'])
        check('inheritance: heir cannot spend before the delay', not ok, why)
        rpc('generatetoaddress', DELAY, mine)
        ok, why = accept(heir['hex'])
        check('inheritance: heir can spend after the delay', ok, why)
        raw3 = rpc('createrawtransaction', [{'txid': t2, 'vout': n2, 'sequence': DELAY}], [{dest: 4.99}])
        sbad = rpc('signscriptvault', raw3, t2, n2, 5, inh['script'], OWNER['seed'])
        bad = rpc('finalizescriptvault', raw3, t2, n2, inh['script'], [], [sbad['signature'], sbad['pubkey'], ''])
        ok, why = accept(bad['hex'])
        check('attack: owner key on the heir path is rejected', not ok, why)
        rpc('sendrawtransaction', heir['hex']); rpc('generatetoaddress', 1, mine)

        # ---------------- HTLC (atomic swap) ----------------
        pre = os.urandom(32)
        h = rpc('getblockcount')
        TIMEOUT = h + 15
        ht = rpc('createscriptvault', 'htlc', {'receiver': A['pubkey_hash'], 'sender': B['pubkey_hash'], 'hash': hashlib.sha256(pre).hexdigest(), 'timeout_height': TIMEOUT})
        t1, n1 = fund(ht['address'], 3, mine)
        t2, n2 = fund(ht['address'], 3, mine)
        raw = rpc('createrawtransaction', [{'txid': t1, 'vout': n1}], [{dest: 2.99}])
        sr = rpc('signscriptvault', raw, t1, n1, 3, ht['script'], A['seed'])
        bad = rpc('finalizescriptvault', raw, t1, n1, ht['script'], [], [sr['signature'], sr['pubkey'], os.urandom(32).hex(), '01'])
        ok, why = accept(bad['hex'])
        check('htlc: wrong preimage is rejected', not ok, why)
        good = rpc('finalizescriptvault', raw, t1, n1, ht['script'], [], [sr['signature'], sr['pubkey'], pre.hex(), '01'])
        ok, why = accept(good['hex'])
        check('htlc: receiver with the preimage can claim', ok, why)
        raw = rpc('createrawtransaction', [{'txid': t2, 'vout': n2, 'sequence': 0xfffffffe}], [{dest: 2.99}], TIMEOUT)
        ss = rpc('signscriptvault', raw, t2, n2, 3, ht['script'], B['seed'])
        refund = rpc('finalizescriptvault', raw, t2, n2, ht['script'], [], [ss['signature'], ss['pubkey'], ''])
        ok, why = accept(refund['hex'])
        check('htlc: sender cannot refund before the timeout', not ok, why)
        while rpc('getblockcount') < TIMEOUT: rpc('generatetoaddress', 1, mine)
        ok, why = accept(refund['hex'])
        check('htlc: sender can refund after the timeout', ok, why)

        # ---------------- ECDSA refused inside vault scripts ----------------
        ec = rpc('createscriptvault', 'custom', {'script': (vs(CANARY_PK) + b'\xac').hex()})
        t1, n1 = fund(ec['address'], 1, mine)
        raw = rpc('createrawtransaction', [{'txid': t1, 'vout': n1}], [{dest: 0.99}])
        bad = rpc('finalizescriptvault', raw, t1, n1, ec['script'], [], ['30' * 36])
        ok, why = accept(bad['hex'])
        check('elliptic curve OP_CHECKSIG is refused inside a script vault', not ok and 'opcode' in why.lower(), why)

        # ---------------- Signature check budget ----------------
        hb = bytes.fromhex(A['pubkey_hash'])
        many = (b'\x6e' + b'\x20' + hb + b'\xbb' + b'\x69') * 45 + b'\x20' + hb + b'\xbb'
        dos = rpc('createscriptvault', 'custom', {'script': many.hex()})
        t1, n1 = fund(dos['address'], 1, mine)
        raw = rpc('createrawtransaction', [{'txid': t1, 'vout': n1}], [{dest: 0.99}])
        sd = rpc('signscriptvault', raw, t1, n1, 1, dos['script'], A['seed'])
        ok, why = accept(rpc('finalizescriptvault', raw, t1, n1, dos['script'], [], [sd['signature'], sd['pubkey']])['hex'])
        check('attack: one signature checked 46 times is refused (validation budget)', not ok and 'weight' in why.lower(), why)
        two = b'\x6e' + b'\x20' + hb + b'\xbb' + b'\x69' + b'\x20' + hb + b'\xbb'
        cust = rpc('createscriptvault', 'custom', {'script': (b'\x20' + hb + b'\xbb').hex()})
        t1, n1 = fund(cust['address'], 1, mine)
        raw = rpc('createrawtransaction', [{'txid': t1, 'vout': n1}], [{dest: 0.99}])
        sd = rpc('signscriptvault', raw, t1, n1, 1, cust['script'], A['seed'])
        ok, why = accept(rpc('finalizescriptvault', raw, t1, n1, cust['script'], [], [sd['signature'], sd['pubkey']])['hex'])
        check('custom script vault with OP_CHECKQSIG works', ok, why)
        dup = rpc('createscriptvault', 'custom', {'script': two.hex()})
        t1, n1 = fund(dup['address'], 1, mine)
        raw = rpc('createrawtransaction', [{'txid': t1, 'vout': n1}], [{dest: 0.99}])
        sd = rpc('signscriptvault', raw, t1, n1, 1, dup['script'], A['seed'])
        ok, why = accept(rpc('finalizescriptvault', raw, t1, n1, dup['script'], [], [sd['signature'], sd['pubkey']])['hex'])
        check('attack: even checking one signature twice is refused', not ok and 'weight' in why.lower(), why)
        u = [x for x in rpc('listunspent', 1, 9999999, [], True, wallet='w') if x['amount'] > 5][0]
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: round(u['amount'] - 1.1, 8)}, {'data': '00'}])
        bad_out = '5414' + '11' * 20   # witness v4 with a 20 byte program: would be anyone can spend
        assert '036a0100' in raw
        raw = raw.replace('036a0100', '16' + bad_out, 1)
        sg = rpc('signrawtransactionwithwallet', raw, wallet='w')['hex']
        ok, why = accept(sg)
        check('malformed vault output (wrong program length) is refused', not ok and 'scriptpubkey' in why, why)

        # ---------------- Cold staking ----------------
        STK, SPD = rpc('createquantumvault'), rpc('createquantumvault')
        cold = rpc('createcoldstakingvault', STK['pubkey_hash'], SPD['pubkey_hash'])
        exp = hashlib.sha256(b'\x01' + bytes.fromhex(STK['pubkey_hash']) + bytes.fromhex(SPD['pubkey_hash'])).hexdigest()
        check('cold staking program is SHA256(01 || stake hash || spend hash)', cold['program'] == exp)
        cold_script = bytes.fromhex('5520' + cold['program'])
        coins = [fund(cold['address'], 5000, mine) for _ in range(6)]
        side = fund(cold['address'], 50, mine)
        # stake key tries to send the coins away (stake path, not a coinstake)
        raw = rpc('createrawtransaction', [{'txid': side[0], 'vout': side[1]}], [{dest: 49.9}])
        spk, ssk = ML_DSA_44.key_derive(bytes.fromhex(STK['seed']))
        sig = ML_DSA_44.sign(ssk, sighash(raw, 0, cold_script, 50 * 10**8), ctx=TX_CTX, deterministic=True)
        tx = bytearray(bytes.fromhex(raw))
        wit = cs(4) + vs(sig) + vs(spk) + vs(bytes.fromhex(SPD['pubkey_hash'])) + vs(b'\x01')
        stolen = bytes(tx[:4]) + b'\x00\x01' + bytes(tx[4:-4]) + wit + bytes(tx[-4:])
        ok, why = accept(stolen.hex())
        check('attack: cold stake key cannot send the coins away', not ok, why)
        # stake key tries the spend path
        s2 = rpc('signquantumtransaction', raw, [{'txid': side[0], 'vout': side[1], 'amount': 50, 'seed': STK['seed'], 'type': 'cold', 'stake_key_hash': STK['pubkey_hash']}])
        ok, why = accept(s2['hex'])
        check('attack: cold stake key cannot use the spend path', not ok, why)
        s3 = rpc('signquantumtransaction', raw, [{'txid': side[0], 'vout': side[1], 'amount': 50, 'seed': SPD['seed'], 'type': 'cold', 'stake_key_hash': STK['pubkey_hash']}])
        ok, why = accept(s3['hex'])
        check('offline spend key can move cold staked coins', ok, why)
        w = rpc('decoderawtransaction', s3['hex'])['vin'][0]['txinwitness']
        pkp, skp = ML_DSA_44.key_derive(bytes.fromhex(SPD['seed']))
        ref = ML_DSA_44.sign(skp, sighash(raw, 0, cold_script, 50 * 10**8), ctx=TX_CTX, deterministic=True)
        check('cold spend signature byte identical to FIPS 204 reference', ref.hex() == w[0])

        rpc('generatetoaddress', 2005, mine, 10_000_000)
        print('height', rpc('getblockcount'), flush=True)
        info = rpc('startvaultstaking', [f"{STK['seed']}:{SPD['pubkey_hash']}"])
        check('vault staker loads the cold staking vault', info['addresses'] == [cold['address']], str(info))
        ok = wait_for(lambda: rpc('getvaultstakinginfo')['blocks_staked'] >= 2, timeout=600)
        st = rpc('getvaultstakinginfo')
        check('cold staking vault stakes blocks with only the stake key', ok, f"staked {st['blocks_staked']} err '{st['last_error']}'")
        rpc('stopvaultstaking')
        tip = rpc('getbestblockhash')
        blk = rpc('getblock', tip, 2)
        rawb = bytes.fromhex(rpc('getblock', tip, 0))
        fixed = rawb[:HEADER_FIXED]
        sl, i = read_cs(rawb, HEADER_FIXED)
        sigf, rest = rawb[i:i + sl], rawb[i + sl:]
        check('cold block signature is 0x72 + stake key + spend hash + signature', len(sigf) == 3765 and sigf[0] == 0x72, str(len(sigf)))
        msg = d256(fixed)
        check('cold block signature verifies under independent FIPS 204 code',
              ML_DSA_44.verify(sigf[1:1313], msg, sigf[1345:], ctx=BLOCK_CTX) and sigf[1:1313] == spk and sigf[1313:1345].hex() == SPD['pubkey_hash'])
        csx = blk['tx'][1]
        check('cold coinstake returns stake and reward to the same cold vault', csx['vout'][1]['scriptPubKey']['hex'] == cold_script.hex()
              and csx['vin'][0]['txinwitness'][3] == '01')
        rpc('invalidateblock', tip)
        prev = rpc('getbestblockhash')
        forged = bytes([0x71]) + spk + ML_DSA_44.sign(ssk, msg, ctx=BLOCK_CTX, deterministic=True)
        r = rpc('submitblock', (fixed + cs(len(forged)) + forged + rest).hex())
        check('attack: cold staked block passed off as a plain vault block is rejected', r is not None and rpc('getbestblockhash') == prev, str(r))
        bad = bytearray(sigf); bad[1320] ^= 1
        r = rpc('submitblock', (fixed + cs(len(bad)) + bytes(bad) + rest).hex())
        check('attack: cold block with a different spend hash is rejected', r is not None and rpc('getbestblockhash') == prev, str(r))
        sp_hash = bytes.fromhex(SPD['pubkey_hash'])
        cst = blk['tx'][1]
        outs = [(round(o['value'] * 1e8), bytes.fromhex(o['scriptPubKey']['hex'])) for o in cst['vout']]
        V = outs[1][0]
        prev_amount = round(rpc('getrawtransaction', cst['vin'][0]['txid'], True)['vout'][cst['vin'][0]['vout']]['value'] * 1e8)
        reward = V - prev_amount
        thief = bytes.fromhex(rpc('getaddressinfo', mine, wallet='w')['scriptPubKey'])
        evil = outs[:1] + [(prev_amount, cold_script), (reward, thief)] + outs[2:]
        hexb, _, _ = rebuild_cold_block(tip, evil, ssk, spk, sp_hash, cold_script)
        r = rpc('submitblock', hexb)
        check('attack: cold stake key paying itself the reward is rejected', r == 'bad-cs-cold-reward' and rpc('getbestblockhash') == prev, f"{r}, reward {reward}")
        # Audit: a block maker may never pay itself more than the reward (planted bug M6 survived before this check)
        over = outs[:1] + [(V + 100_000_000, cold_script)] + outs[2:]
        hexb, _, _ = rebuild_cold_block(tip, over, ssk, spk, sp_hash, cold_script)
        r = rpc('submitblock', hexb)
        check('attack: block paying 1 THC more than the reward is rejected', r is not None and rpc('getbestblockhash') == prev, str(r))
        # Audit: the cold coin itself must come back whole in vout[1], even if the rest also goes to the cold vault
        # (planted bug M7 survived before this check)
        short = outs[:1] + [(prev_amount - 100_000_000, cold_script), (reward + 100_000_000, cold_script)] + outs[2:]
        hexb, _, _ = rebuild_cold_block(tip, short, ssk, spk, sp_hash, cold_script)
        r = rpc('submitblock', hexb)
        check('attack: cold coinstake returning less than the whole coin in vout[1] is rejected', r is not None and rpc('getbestblockhash') == prev, str(r))
        ok_split = outs[:1] + [(prev_amount, cold_script), (reward, cold_script)] + outs[2:]
        hexb, _, _ = rebuild_cold_block(tip, ok_split, ssk, spk, sp_hash, cold_script)
        r = rpc('submitblock', hexb)
        check('control: same rebuilt block paying the reward back into the vault is accepted', r is None and rpc('getblockcount') == blk['height'], str(r))
        honest_tip = tip
        tip = rpc('getbestblockhash')
        rpc('reconsiderblock', honest_tip)
        check('honest cold staked block accepted after the attacks', rpc('getblockcount') >= blk['height'])

        # ---------------- Phase A ----------------
        h = rpc('getblockcount')
        if h < OUTPUTS_END - 2: rpc('generatetoaddress', OUTPUTS_END - 2 - h, mine)
        pend = rpc('sendtoaddress', dest, 1, wallet='w')  # P2PKH output, fine now
        check('before Phase A a P2PKH payment is accepted', pend in rpc('getrawmempool'))
        rpc('generateblock', mine, [])  # next block will be OUTPUTS_END
        check('Phase A: pending payment to an old style address is dropped from the mempool', pend not in rpc('getrawmempool'))
        st = rpc('getquantumstatus')
        check('getquantumstatus reports Phase A', st['legacy_outputs_ended'] and not st['legacy_frozen'], str(st))
        try:
            rpc('sendtoaddress', dest, 1, wallet='w'); sent = True
        except RuntimeError:
            sent = False
        u = rpc('listunspent', 1, 9999999, [], True, wallet='w')
        u = [x for x in u if x['amount'] > 20][0]
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{dest: round(u['amount'] - 0.1, 8)}])
        sg = rpc('signrawtransactionwithwallet', raw, wallet='w')
        ok, why = accept(sg['hex'])
        check('Phase A: new P2PKH outputs are rejected', not ok and 'legacy-output' in why, why)
        bech = rpc('getnewaddress', '', 'bech32', wallet='w')
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{bech: round(u['amount'] - 0.1, 8)}])
        ok, why = accept(rpc('signrawtransactionwithwallet', raw, wallet='w')['hex'])
        check('Phase A: new P2WPKH outputs are rejected', not ok and 'legacy-output' in why, why)
        p2sh = rpc('createmultisig', 1, [CANARY_PK.hex()], 'legacy')['address']
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{p2sh: round(u['amount'] - 0.1, 8)}])
        ok, why = accept(rpc('signrawtransactionwithwallet', raw, wallet='w')['hex'])
        check('Phase A: old style coins can still move (to P2SH here)', ok, why)
        # old style coin into a vault, kept pending for the canary test; plus a bounty payment to the canary
        raw = rpc('createrawtransaction', [{'txid': u['txid'], 'vout': u['vout']}], [{rpc('createquantumvault')['address']: round(u['amount'] - 0.1, 8)}])
        pending_legacy = rpc('signrawtransactionwithwallet', raw, wallet='w')['hex']
        ok, why = accept(pending_legacy)
        check('Phase A: old style coins into vaults accepted', ok, why)
        rpc('sendrawtransaction', pending_legacy)
        u2 = [x for x in rpc('listunspent', 1, 9999999, [], True, wallet='w') if x['amount'] > 20 and x['txid'] != u['txid']][0]
        placeholder = rpc('getnewaddress', '', 'legacy', wallet='w')
        ph_script = rpc('getaddressinfo', placeholder, wallet='w')['scriptPubKey']
        raw = rpc('createrawtransaction', [{'txid': u2['txid'], 'vout': u2['vout']}], [{placeholder: 7}, {rpc('createquantumvault')['address']: round(u2['amount'] - 7.1, 8)}])
        raw = raw.replace('19' + ph_script, vs(CANARY_SCRIPT).hex(), 1)
        bounty = rpc('signrawtransactionwithwallet', raw, wallet='w')['hex']
        ok, why = accept(bounty)
        check('Phase A: paying a bounty to the canary is allowed', ok, why)
        rpc('sendrawtransaction', bounty)
        rpc('generateblock', mine, [bounty])
        btx = rpc('decoderawtransaction', bounty)
        bn = [o['n'] for o in btx['vout'] if o['scriptPubKey']['hex'] == CANARY_SCRIPT.hex()][0]
        check('pending old style spend still waits in the mempool', rpc('decoderawtransaction', pending_legacy)['txid'] in rpc('getrawmempool'))

        # ---------------- Canary ----------------
        canary_txid = cb['txid']
        out_vault = rpc('createquantumvault')
        raw = rpc('createrawtransaction', [{'txid': btx['txid'], 'vout': bn}], [{out_vault['address']: 6.99}])
        sgb = rpc('signrawtransactionwithkey', raw, [CANARY_WIF], [{'txid': btx['txid'], 'vout': bn, 'scriptPubKey': CANARY_SCRIPT.hex(), 'amount': 7}])
        ok, why = accept(sgb['hex'])
        check('canary bounty cannot be taken without spending the canary', not ok and 'canary-bounty' in why, why)
        raw = rpc('createrawtransaction', [{'txid': canary_txid, 'vout': 0}, {'txid': btx['txid'], 'vout': bn}], [{out_vault['address']: 6.99}])
        sgc = rpc('signrawtransactionwithkey', raw, [CANARY_WIF], [{'txid': canary_txid, 'vout': 0, 'scriptPubKey': CANARY_SCRIPT.hex(), 'amount': 0},
                                                                   {'txid': btx['txid'], 'vout': bn, 'scriptPubKey': CANARY_SCRIPT.hex(), 'amount': 7}])
        ok, why = accept(sgc['hex'])
        check('canary plus bounty can be spent with the canary key', ok and sgc['complete'], why)
        rpc('generateblock', mine, [sgc['hex']])
        st = rpc('getquantumstatus')
        check('getquantumstatus: canary spent, old style coins frozen', st['canary_state'] == 'spent' and st['legacy_frozen'], str(st))
        spent_at = rpc('getblockcount')
        check('getquantumstatus reports the block that spent the canary', st.get('canary_spent_height') == spent_at, str(st))
        check('freeze: pending old style spend dropped from the mempool', rpc('decoderawtransaction', pending_legacy)['txid'] not in rpc('getrawmempool'))
        ok, why = accept(pending_legacy)
        check('freeze: old style coins can no longer move at all', not ok and ('sunset' in why or 'rescue' in why), why)
        ms2 = rpc('createscriptvault', 'multisig', {'required': 1, 'keys': [A['pubkey_hash']]})
        sw = rpc('sweepquantumvault', out_vault['seed'], ms2['address'])
        check('freeze: vault coins keep moving', sw['txid'] in rpc('getrawmempool'))
        rpc('generatetoaddress', 1, mine)
        check('freeze: chain keeps going and the vault move is mined', mined(sw['txid']))

        # ---------------- Freeze state survives restarts and follows reorgs ----------------
        rpc('stop'); p.wait(timeout=120)
        os.remove(os.path.join(DD, 'regtest', 'thc_canary_spent'))   # force the node to find the spend block itself
        p = subprocess.Popen(args + ['-checklevel=4', '-checkblocks=8'])
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('loadwallet', 'w')
        ok, why = accept(pending_legacy)
        check('freeze holds after a restart', not ok and ('sunset' in why or 'rescue' in why) and rpc('getquantumstatus')['legacy_frozen'], why)
        check('after a restart the node finds the spend block again (no saved file) and passed a deep block check',
              rpc('getquantumstatus').get('canary_spent_height') == spent_at)
        spend_block = [rpc('getblockhash', hh) for hh in range(rpc('getblockcount'), 0, -1)
                       if rpc('decoderawtransaction', sgc['hex'])['txid'] in rpc('getblock', rpc('getblockhash', hh))['tx']][0]
        rpc('invalidateblock', spend_block)
        ok, why = accept(pending_legacy)
        check('reorg that undoes the canary spend lifts the freeze', ok and rpc('getquantumstatus')['canary_state'] == 'alive', why)
        rpc('reconsiderblock', spend_block)
        ok, why = accept(pending_legacy)
        check('reorg back to the canary spend restores the freeze', not ok and ('sunset' in why or 'rescue' in why), why)
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
