#!/usr/bin/env python3
"""Claims keep addresses one to one (Tim, Dec 16): every old address moves to its own new vault address.

Runs the same RPC steps the wallet buttons use (THC Tools > Protect your coins, Open My Old Wallet) on regtest and
checks that no two old addresses are merged, every old address gets a distinct vault address of the wallet, and each
pays only its own fee share. Test keys are made here for regtest only.
"""
import os, secrets, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18991; t.DD = '/tmp/thc_one_to_one'
t.QTUMD = os.environ.get('HEMPCOIND', t.QTUMD)
rpc = t.rpc
CLAIM_LAST = 110
PHASE_A = 2600
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def sats(x):
    return int(round(float(x) * 1e8))


def start():
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-txindex', f'-thcclaimlastblock={CLAIM_LAST}',
            '-thcsunsetheight=0', f'-thcoutputsendheight={PHASE_A}']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def test_key():
    d = secrets.randbelow(t.N - 1) + 1
    x, y = t.ec_mul(d)
    pub = (b'\x02' if y % 2 == 0 else b'\x03') + x.to_bytes(32, 'big')
    wif = t.b58check(b'\xef' + d.to_bytes(32, 'big') + b'\x01')
    return pub.hex(), wif


def plan_outputs(groups, vault_for, first):
    """Same fee rule as the wallet: 450 sat/vbyte, 180 bytes per old coin, 50 per vault output, 12 once per tx."""
    outs, left = {}, 0
    for a, coins in groups:
        s = sum(c[2] for c in coins)
        fee = 450 * (180 * len(coins) + 50) + (450 * 12 if not outs else 0)
        if s <= fee + 1000: left += 1; continue
        outs[vault_for[a]] = (s - fee) / 1e8
    return outs, left


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = w('w'), w('miner')
        own = [W('getnewaddress', '', 'legacy') for _ in range(3)]
        keys = [test_key() for _ in range(2)]
        old = [rpc('deriveaddresses', rpc('getdescriptorinfo', f'pkh({pub})')['descriptor'])[0] for pub, _ in keys]
        # carried over coins in the claim window: 3 wallet addresses and 2 old wallet keys
        for a, n in zip(own + old, (30, 25, 20, 20, 15)):
            rpc('generatetoaddress', n, a)
        rpc('generatetoaddress', 2200 - CLAIM_LAST, M('getnewaddress', '', 'legacy'))

        # ---- Protect your coins (wallet signs) ----
        lu = [u for u in W('listunspent', 1) if not u['scriptPubKey'].startswith('5220') and u.get('spendable', True)]
        by = {}
        for u in lu: by.setdefault(u['address'], []).append((u['txid'], u['vout'], sats(u['amount'])))
        before = {a: sum(c[2] for c in by[a]) for a in by}
        check('wallet sees 3 old addresses with coins', sorted(by) == sorted(own), f'{len(by)} addresses')
        vault_for = {a: W('getnewvaultaddress', f'from {a}') for a in by}   # label names the old address (build 21)
        groups = list(by.items())
        outs, left = plan_outputs(groups, vault_for, True)
        ins = [{'txid': c[0], 'vout': c[1]} for _, cs in groups for c in cs]
        raw = rpc('createrawtransaction', ins, outs)
        st = W('signrawtransactionwithwallet', raw)
        check('protect: wallet signs every old coin', st['complete'])
        txid = rpc('sendrawtransaction', st['hex'])
        rpc('generatetoaddress', 1, M('getnewaddress'))
        tx = rpc('getrawtransaction', txid, True)
        vouts = tx['vout']
        dests = [o['scriptPubKey']['address'] for o in vouts]
        check('protect: one output per old address, none merged', len(vouts) == 3 and len(set(dests)) == 3, f'{len(vouts)} outputs')
        check('protect: every output is a vault address of this wallet',
              all(o['scriptPubKey']['hex'].startswith('5220') and W('getaddressinfo', o['scriptPubKey']['address'])['ismine'] for o in vouts))
        ok = all(abs(sats(o['value']) - (before[a] - 450 * (180 * len(by[a]) + 50) - (450 * 12 if i == 0 else 0))) == 0
                 for i, (a, o) in enumerate(zip([g[0] for g in groups], vouts)))
        check('protect: each address keeps its own balance minus only its own fee share', ok and left == 0)
        rest = [u for u in W('listunspent', 1) if not u['scriptPubKey'].startswith('5220')]
        check('protect: no old coin left behind', not rest, f'{len(rest)} left')

        # ---- Open My Old Wallet (old keys sign, nothing imported) ----
        descs = [f'pkh({pub})' for pub, _ in keys]
        found = rpc('scantxoutset', 'start', descs)['unspents']
        by2 = {}
        for u in found: by2.setdefault(u['scriptPubKey'], []).append((u['txid'], u['vout'], sats(u['amount'])))
        check('sweep: scan finds both old addresses', len(by2) == 2, f'{len(found)} coins')
        old_of = {s: rpc('decodescript', s)['address'] for s in by2}
        vault2 = {s: W('getnewvaultaddress', f'from {old_of[s]}') for s in by2}
        groups2 = list(by2.items())
        outs2, left2 = plan_outputs(groups2, vault2, True)
        ins2 = [{'txid': c[0], 'vout': c[1]} for _, cs in groups2 for c in cs]
        prev = [{'txid': c[0], 'vout': c[1], 'scriptPubKey': s, 'amount': c[2] / 1e8} for s, cs in groups2 for c in cs]
        raw2 = rpc('createrawtransaction', ins2, outs2)
        st2 = rpc('signrawtransactionwithkey', raw2, [wif for _, wif in keys], prev)
        check('sweep: old keys sign in memory', st2['complete'])
        txid2 = rpc('sendrawtransaction', st2['hex'])
        rpc('generatetoaddress', 1, M('getnewaddress'))
        v2 = rpc('getrawtransaction', txid2, True)['vout']
        d2 = [o['scriptPubKey']['address'] for o in v2]
        check('sweep: two old addresses become two new vault addresses', len(v2) == 2 and len(set(d2)) == 2 and left2 == 0)
        check('sweep: new vault addresses belong to this wallet',
              all(o['scriptPubKey']['hex'].startswith('5220') and W('getaddressinfo', o['scriptPubKey']['address'])['ismine'] for o in v2))
        labels_ok = all(vault_for[a] in W('getaddressesbylabel', f'from {a}') for a in vault_for) and \
            all(vault2[s] in W('getaddressesbylabel', f'from {old_of[s]}') for s in vault2)
        check('each claimed vault is labeled with the old address it came from', labels_ok)
        all_vault = set(dests + d2)
        check('no vault address is shared between old addresses', len(all_vault) == 5)

        # ---- an address too small for its own fee stays put, never merged ----
        tiny = W('getnewaddress', '', 'legacy')
        groups3 = [('big', [('x', 0, 5_000_000_000)]), ('tiny', [('y', 0, 50_000)])]
        o3, l3 = plan_outputs(groups3, {'big': 'B', 'tiny': 'T'}, True)
        check('dust address is left where it is, not folded into another', list(o3) == ['B'] and l3 == 1)
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
