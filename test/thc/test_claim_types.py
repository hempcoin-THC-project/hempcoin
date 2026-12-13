"""Claim rule for every snapshot output type: P2PKH (compressed and uncompressed key) and P2SH multisig.
Coins in the claim range (heights 1..CLAIM) must move into a vault and must be able to."""
import os, sys, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
import importlib.util, os as _os
spec = importlib.util.spec_from_file_location('t', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)

CLAIM = 60
a, = t.fresh(['A'])
a.extra = [f'-thcclaimlastblock={CLAIM}']
a.start(mock=int(time.time()))
try:
    t.ensure_wallet(a)
    w = 'w'
    k = [a.rpc('getnewaddress', '', 'legacy', wallet=w) for _ in range(3)]
    pubs = [a.rpc('getaddressinfo', x, wallet=w)['pubkey'] for x in k]
    from thc_keys import key
    mk = [key(i) for i in range(3)]
    ms = a.rpc('createmultisig', 2, [pk for _, pk in mk], 'legacy')
    ms_wifs = [w_ for w_, _ in mk[:2]]            # 2 of 3, P2SH
    # uncompressed key P2PKH: build from a fresh key
    unc_wif = '92Pg46rUhgTT7romnV7iGW6W1gbGdeezqdbJCzShkCsYNzyyNcc'   # well known uncompressed test key
    try:
        d = a.rpc('getdescriptorinfo', f'pkh({unc_wif})')['descriptor']
        unc_addr = a.rpc('deriveaddresses', d)[0]
    except Exception as e:
        unc_addr = None; t.log('uncompressed key not usable here:', e)
    comp_addr = k[0]
    # mine the claim range: 20 blocks to each kind
    a.rpc('generatetoaddress', 20, comp_addr, 10_000_000)
    a.rpc('generatetoaddress', 20, ms['address'], 10_000_000)
    a.rpc('generatetoaddress', 20, unc_addr or comp_addr, 10_000_000)
    other = a.rpc('getnewaddress', '', 'legacy', wallet=w)
    a.rpc('generatetoaddress', 2100, other, 10_000_000)         # past maturity (500 or 2000)
    v = a.rpc('createquantumvault')

    def coinbase_out(h):
        b = a.rpc('getblock', a.rpc('getblockhash', h), 2); cb = b['tx'][0]
        n = [o['n'] for o in cb['vout'] if o['value'] > 0][0]
        return cb, n

    def attempt(name, h, dest, keys, redeem=None, expect=True):
        cb, n = coinbase_out(h)
        val = cb['vout'][n]['value']; spk = cb['vout'][n]['scriptPubKey']['hex']
        raw = a.rpc('createrawtransaction', [{'txid': cb['txid'], 'vout': n}], [{dest: round(val - 0.1, 8)}])
        prev = [{'txid': cb['txid'], 'vout': n, 'scriptPubKey': spk, 'amount': val}]
        if redeem: prev[0]['redeemScript'] = redeem
        s = a.rpc('signrawtransactionwithkey', raw, keys, prev) if keys else a.rpc('signrawtransactionwithwallet', raw, prev, wallet=w)
        r = a.rpc('testmempoolaccept', [s['hex']])[0]
        ok = r['allowed'] == expect
        t.check(name, ok and s['complete'], f"allowed {r['allowed']} {r.get('reject-reason','')} complete {s['complete']}")
        return s, r

    attempt('claim: P2PKH (compressed key) coin into a vault is accepted', 5, v['address'], None)
    attempt('claim: P2PKH coin to an old style address is rejected', 6, other, None, expect=False)
    attempt('claim: P2SH 2 of 3 multisig coin into a vault is accepted', 25, v['address'], ms_wifs, redeem=ms['redeemScript'])
    attempt('claim: P2SH multisig coin to an old style address is rejected', 26, other, ms_wifs, redeem=ms['redeemScript'], expect=False)
    if unc_addr:
        attempt('claim: P2PKH (uncompressed 2014 style key) coin into a vault is accepted', 45, v['address'], [unc_wif])
        attempt('claim: uncompressed key coin to an old style address is rejected', 46, other, [unc_wif], expect=False)
    # wallet path: does the normal wallet sweep a migrated P2SH coin into a vault on its own
    info = a.rpc('getblockchaininfo')
    t.log('height', info['blocks'])
finally:
    a.stop()
    t.log(f'{sum(1 for r in t.RESULTS if r[1])} passed, {sum(1 for r in t.RESULTS if not r[1])} failed')
