#!/usr/bin/env python3
"""Build 19: claims pay each old address into its own vault address as staking pieces (Tim, Dec 16).

A big coin that wins a block rests 500 blocks, so a large balance held as one coin goes fully idle after its first
win, and cold vault coins are never split by the staker. The wallet buttons (THC Tools > Protect your coins, Open My
Old Wallet) now pay each old address as pieces of about 10,000 THC (at most 100) to that address's own vault address.

This runs the same steps on regtest, with the same rules as src/qt/thctoolspage.cpp (ClaimPieces, ClaimFee,
PlanClaimParts, AddPieces, BuildClaimTx), and checks:
  * pieces: a big address becomes N pieces at ONE vault address, never another address's
  * small addresses (under 20,000 THC) stay one coin
  * each address keeps its own balance minus only its own fee share
  * the chain and the mempool accept one transaction paying the same vault address many times
  * a transaction planned at the size limit is standard
  * the planner never puts two addresses into one output and keeps every transaction under 90,000 vbytes
Test keys are made here for regtest only.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_one_to_one_claim as o
t = o.t
t.PORT = 18993; t.DD = '/tmp/thc_claim_pieces'
rpc = t.rpc
COIN = 100_000_000
TARGET, MAXP, TX_VB = 10_000 * COIN, 100, 90_000
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def pieces(amount):
    return 1 if amount < 2 * TARGET else min(amount // TARGET, MAXP)


def fee(coins, npieces, first):
    return 450 * (180 * coins + 50 * npieces) + (450 * 12 if first else 0)


def plan(groups, amount):
    """Same as PlanClaimParts: transactions under 90,000 vbytes; a group may be cut into slices, never merged."""
    parts, used = [[]], 12
    for key, idx in groups:
        cur = [key, [], 0]
        for i in idx:
            ns = cur[2] + amount[i]
            extra = 180 + 50 * (pieces(ns) - (pieces(cur[2]) if cur[1] else 0))
            if used + extra > TX_VB:
                if cur[1]: parts[-1].append(cur)
                parts.append([]); used = 12
                cur = [key, [], 0]
                extra = 180 + 50 * pieces(amount[i])
            cur[1].append(i); cur[2] += amount[i]; used += extra
        if cur[1]: parts[-1].append(cur)
    return [p for p in parts if p]


def add_pieces(outs, addr, net, gross):
    n = pieces(gross); each = net // n
    outs.append((addr, net - each * (n - 1)))
    outs += [(addr, each)] * (n - 1)


def build(ins, outs, script_of):
    return t.ser_tx(2, [(tx, n, 0xffffffff) for tx, n in ins], [(v, script_of(a)) for a, v in outs], 0).hex()


def main():
    import shutil
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = o.start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = o.w('w'), o.w('miner')
        script_of = lambda a: bytes.fromhex(W('getaddressinfo', a)['scriptPubKey'])
        big, mid, small = (W('getnewaddress', '', 'legacy') for _ in range(3))
        key_pub, key_wif = o.test_key()
        old = rpc('deriveaddresses', rpc('getdescriptorinfo', f'pkh({key_pub})')['descriptor'])[0]
        for a, n in ((big, 40), (mid, 3), (old, 20)):
            rpc('generatetoaddress', n, a)
        rpc('generatetoaddress', 2200 - o.CLAIM_LAST, M('getnewaddress', '', 'legacy'))
        M('sendtoaddress', small, 5000)   # under 20,000 THC: must stay one coin
        rpc('generatetoaddress', 1, M('getnewaddress', '', 'legacy'))
        reward = o.sats(rpc('getblock', rpc('getblockhash', 1), 2)['tx'][0]['vout'][0]['value'])
        print(f'regtest block reward {reward / COIN} THC', flush=True)

        # ---- Protect your coins ----
        lu = [u for u in W('listunspent', 1) if not u['scriptPubKey'].startswith('5220') and u.get('spendable', True)]
        coins, by = [], {}
        for u in lu:
            by.setdefault(u['address'], []).append(len(coins)); coins.append((u['txid'], u['vout'], o.sats(u['amount'])))
        amount = [c[2] for c in coins]
        groups = [(a, by[a]) for a in (big, mid, small) if a in by]
        before = {a: sum(amount[i] for i in idx) for a, idx in groups}
        check('wallet sees big, medium and small old addresses', len(groups) == 3,
              ', '.join(f'{before[a] / COIN:,.0f}' for a, _ in groups))
        parts = plan(groups, amount)
        check('small wallet: one transaction', len(parts) == 1, f'{len(parts)}')
        vault_for, txids = {}, []
        for part in parts:
            ins, outs = [], []
            for key, idx, s in part:
                f = fee(len(idx), pieces(s), not outs)
                if s <= f + 1000: continue
                vault_for.setdefault(key, W('getnewvaultaddress', 'vault'))
                ins += [(coins[i][0], coins[i][1]) for i in idx]
                add_pieces(outs, vault_for[key], s - f, s)
            st = W('signrawtransactionwithwallet', build(ins, outs, script_of))
            ok, why = t.accept(st['hex']) if st['complete'] else (False, 'not signed')
            check('protect: mempool accepts one transaction paying the same vault address many times', ok, why)
            txids.append(rpc('sendrawtransaction', st['hex']))
        rpc('generatetoaddress', 1, M('getnewaddress'))
        vouts = [v for tx in txids for v in rpc('getrawtransaction', tx, True)['vout']]
        at = {}
        for v in vouts: at.setdefault(v['scriptPubKey']['address'], []).append(o.sats(v['value']))
        exp_big = pieces(before[big])
        check('big address arrives as staking pieces at ONE vault address', len(at[vault_for[big]]) == exp_big and exp_big > 1,
              f'{exp_big} pieces of about {max(at[vault_for[big]]) / COIN:,.0f} THC')
        check('pieces are about 10,000 THC (only the fee share below it)',
              all(TARGET - COIN <= x < 2 * TARGET for x in at[vault_for[big]]))
        check('small address (under 20,000 THC) stays one coin', len(at[vault_for[small]]) == 1)
        check('three old addresses, three distinct vault addresses, none shared', len(set(vault_for.values())) == 3 and len(at) == 3)
        ok = all(sum(at[vault_for[a]]) == before[a] - fee(len(idx), pieces(before[a]), i == 0) for i, (a, idx) in enumerate(groups))
        check('each address keeps its own balance minus only its own fee share', ok)
        check('every piece is a vault coin of this wallet',
              all(v['scriptPubKey']['hex'].startswith('5220') and W('getaddressinfo', v['scriptPubKey']['address'])['ismine'] for v in vouts))
        lv = [u for u in W('listunspent', 0) if u['address'] == vault_for[big]]
        check('the wallet lists every piece as its own spendable coin', len(lv) == exp_big, f'{len(lv)}')

        # ---- Open My Old Wallet: old key signs, pieces go to a new vault address ----
        found = rpc('scantxoutset', 'start', [f'pkh({key_pub})'])['unspents']
        c2 = [(u['txid'], u['vout'], o.sats(u['amount']), u['scriptPubKey']) for u in found]
        s2 = sum(c[2] for c in c2)
        v2 = W('getnewvaultaddress', 'vault')
        f2 = fee(len(c2), pieces(s2), True)
        outs2 = []
        add_pieces(outs2, v2, s2 - f2, s2)
        prev = [{'txid': c[0], 'vout': c[1], 'scriptPubKey': c[3], 'amount': c[2] / COIN} for c in c2]
        st2 = rpc('signrawtransactionwithkey', build([(c[0], c[1]) for c in c2], outs2, script_of), [key_wif], prev)
        check('sweep: old key signs the pieces transaction in memory', st2['complete'])
        tx2 = rpc('sendrawtransaction', st2['hex'])
        rpc('generatetoaddress', 1, M('getnewaddress'))
        out2 = rpc('getrawtransaction', tx2, True)['vout']
        check('sweep: old address arrives as pieces at its own new vault address',
              len(out2) == pieces(s2) and {x['scriptPubKey']['address'] for x in out2} == {v2} and v2 not in vault_for.values(),
              f'{len(out2)} pieces')

        # ---- planner at scale (no chain): many addresses and one huge address ----
        amt = [3_100_000 * COIN] + [50_000 * COIN] * 3000 + [5 * COIN] * 50000
        grp = [('huge', [0])] + [(f'm{i}', [1 + i]) for i in range(3000)] + [(f's{i}', [3001 + i]) for i in range(50000)]
        pl = plan(grp, amt)
        sizes = [12 + sum(180 * len(sl[1]) + 50 * pieces(sl[2]) for sl in part) for part in pl]
        check('planner keeps every transaction under 90,000 vbytes', max(sizes) <= TX_VB, f'{len(pl)} transactions, largest {max(sizes):,} vbytes')
        keys = [sl[0] for part in pl for sl in part]
        check('planner never merges addresses (each slice is one address)', len(keys) == len(grp) and len(set(keys)) == len(grp))
        check('3.1M address becomes 100 pieces of 31,000 THC', pieces(amt[0]) == 100 and amt[0] // 100 == 31_000 * COIN)

        # ---- a transaction at the size limit is standard ----
        many = [W('getnewaddress', '', 'legacy') for _ in range(40)]
        for a in many: M('sendtoaddress', a, 20000)
        rpc('generatetoaddress', 1, M('getnewaddress', '', 'legacy'))
        lu = [u for u in W('listunspent', 1) if u['address'] in many]
        cs3 = [(u['txid'], u['vout'], o.sats(u['amount'])) for u in lu]
        s3 = sum(c[2] for c in cs3)
        v3 = W('getnewvaultaddress', 'vault')
        outs3 = []
        add_pieces(outs3, v3, s3 - fee(len(cs3), MAXP, True), s3)
        while len(outs3) < MAXP:   # force 100 pieces even if regtest balances are small: split the largest
            k = max(range(len(outs3)), key=lambda j: outs3[j][1])
            outs3.append((v3, outs3[k][1] // 2)); outs3[k] = (v3, outs3[k][1] - outs3[-1][1])
        st3 = W('signrawtransactionwithwallet', build([(c[0], c[1]) for c in cs3], outs3, script_of))
        ok3, why3 = t.accept(st3['hex'])
        vb = rpc('decoderawtransaction', st3['hex'])['vsize']
        check('100 pieces to one vault address in one transaction is standard', ok3, f'{vb} vbytes, {why3}')
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
