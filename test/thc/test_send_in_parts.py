#!/usr/bin/env python3
"""Big sends split automatically (build 21, Dec 27 2026).

A payment that needs more vault coins than one standard transaction holds is refused by the normal send path with
"(Transaction too large)". The Send screen then plans it as several transactions to the same address, each funded
only by its own coins (fundrawtransaction with add_inputs false), and sends them after the person confirms.
This test runs the same RPC steps on regtest and checks the result.
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18993; t.DD = '/tmp/thc_send_parts'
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


def plan_and_send(W, dest, amount, subtract=False, per_part=80, picked=None):
    """Same plan as SendCoinsDialog::sendInParts."""
    coins = [c for c in W('listunspent', 1) if c['scriptPubKey'].startswith('5220') and c.get('spendable', True)
             and (picked is None or (c['txid'], c['vout']) in picked)]
    coins.sort(key=lambda c: -sats(c['amount']))
    left, at, parts = sats(amount), 0, []
    while left > 0 and at < len(coins):
        ins, s = [], 0
        while len(ins) < per_part and at < len(coins) and s < left + 10**8:
            ins.append({'txid': coins[at]['txid'], 'vout': coins[at]['vout']}); s += sats(coins[at]['amount']); at += 1
        want = min(left, s)
        f = W('fundrawtransaction', rpc('createrawtransaction', ins, {dest: want / 1e8}), {'add_inputs': False, 'subtractFeeFromOutputs': [0]})
        fee = sats(f['fee'])
        if not subtract:
            want = min(left, s - fee - fee // 4 - 10000)
            f = W('fundrawtransaction', rpc('createrawtransaction', ins, {dest: want / 1e8}), {'add_inputs': False})
        parts.append((f['hex'], sats(f['fee']), want - (sats(f['fee']) if subtract else 0)))
        left -= want
    assert left <= 0, 'not enough coins'
    txids = []
    for hx, _, _ in parts:
        st = W('signrawtransactionwithwallet', hx)
        assert st['complete']
        txids.append(rpc('sendrawtransaction', st['hex']))
    return parts, txids


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = w('w'), w('miner')
        rpc('generatetoaddress', CLAIM_LAST, M('getnewaddress', '', 'legacy'))
        rpc('generatetoaddress', 2200 - CLAIM_LAST, M('getnewaddress', '', 'legacy'))
        # 150 vault coins of 2 THC each in the test wallet, spread over 30 vault addresses
        vaults = [W('getnewvaultaddress', 'vault') for _ in range(30)]
        for k in range(3):
            M('sendmany', '', {v: 2 for v in vaults})
            M('sendmany', '', {v: 2 for v in vaults})
            rpc('generatetoaddress', 1, M('getnewaddress'))
        M('sendmany', '', {v: 2 for v in vaults}); M('sendmany', '', {v: 2 for v in vaults})
        rpc('generatetoaddress', 1, M('getnewaddress'))
        n = len([c for c in W('listunspent', 1) if c['scriptPubKey'].startswith('5220')])
        check('wallet holds 240 small vault coins', n == 240, f'{n} coins')
        dest = M('getnewaddress', '', 'legacy')

        # the normal path refuses: too many coins for one transaction
        try:
            W('sendtoaddress', dest, 300); normal = 'sent'
        except RuntimeError as e:
            normal = str(e)
        check('normal send refuses (too many coins for one transaction)', 'Transaction too large' in normal or 'exceeds the maximum weight' in normal, normal[:90])

        before = sats(M('getreceivedbyaddress', dest, 0))
        parts, txids = plan_and_send(W, dest, 300)
        rpc('generatetoaddress', 1, M('getnewaddress'))
        got = sats(M('getreceivedbyaddress', dest, 1)) - before
        check('payment went out in several transactions', len(parts) >= 2, f'{len(parts)} parts')
        check('recipient got exactly the amount', got == 300 * 10**8, f'{got / 1e8} THC')
        check('every part confirmed', all(rpc('getrawtransaction', x, True).get('confirmations', 0) >= 1 for x in txids))
        sizes = [rpc('getrawtransaction', x, True)['vsize'] for x in txids]
        check('each part is a standard size transaction (under 100,000 vbytes)', max(sizes) < 100000, f'largest {max(sizes)} vB')
        ins_per = [len(rpc('getrawtransaction', x, True)['vin']) for x in txids]
        check('no part uses more than 80 coins', max(ins_per) <= 80, str(ins_per))
        chg = []
        for x in txids:
            for o in rpc('getrawtransaction', x, True)['vout']:
                a = o['scriptPubKey'].get('address')
                if a and a != dest: chg.append(o['scriptPubKey']['hex'])
        check('change went back to vault addresses', all(h.startswith('5220') for h in chg), f'{len(chg)} change outputs')
        fees = sum(f for _, f, _ in parts)
        vb_per_coin = fees / 1000 / sum(ins_per)   # regtest fee rate here is 1,000 sat per vbyte (-fallbackfee=0.01)
        check('fees match vault input size (about 975 vbytes a coin)', 900 < vb_per_coin < 1100, f'{fees / 1e8} THC for {sum(ins_per)} coins, {vb_per_coin:.0f} vB a coin')

        # subtract fee from amount: recipient gets the amount minus fees
        before = sats(M('getreceivedbyaddress', dest, 0))
        parts2, txids2 = plan_and_send(W, dest, 100, subtract=True)
        rpc('generatetoaddress', 1, M('getnewaddress'))
        got2 = sats(M('getreceivedbyaddress', dest, 1)) - before
        fees2 = sum(f for _, f, _ in parts2)
        check('subtract fee: recipient gets amount minus the fees', got2 == 100 * 10**8 - fees2, f'{got2 / 1e8} THC, fees {fees2 / 1e8}')

        # Coin Control: only the picked coins are spent
        M('sendmany', '', {v: 2 for v in vaults}); M('sendmany', '', {v: 2 for v in vaults})
        M('sendmany', '', {v: 2 for v in vaults}); M('sendmany', '', {v: 2 for v in vaults})
        rpc('generatetoaddress', 1, M('getnewaddress'))
        avail = [c for c in W('listunspent', 1) if c['scriptPubKey'].startswith('5220')]
        # Tick whole vault addresses, in order, until they hold enough for 150 THC plus fees (the coins left at any
        # one address depend on what the earlier sends picked).
        chosen_addrs, total = set(), 0
        for v in vaults:
            if total >= 160 * 10**8: break
            chosen_addrs.add(v)
            total += sum(sats(c['amount']) for c in avail if c['address'] == v)
        picked = {(c['txid'], c['vout']) for c in avail if c['address'] in chosen_addrs}
        parts3, txids3 = plan_and_send(W, dest, 150, picked=picked)
        used = {(i['txid'], i['vout']) for x in txids3 for i in rpc('getrawtransaction', x, True)['vin']}
        check('coin control: split send spends only the picked coins', used and used <= picked, f'{len(used)} used of {len(picked)} picked, {len(parts3)} parts')
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=60)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
