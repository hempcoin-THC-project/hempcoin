#!/usr/bin/env python3
"""Stuck payments with vault coins (build 21 step 4, Dec 27 2026).

Bump fee (replace a low fee payment with a higher fee one) and child pays for parent (spend an unconfirmed output with a
high fee) are inherited from Bitcoin Core, which sizes inputs for elliptic curve signatures. THC vault inputs carry a
3.7 KB ML-DSA signature and key. This checks both paths with vault coins.
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18996; t.DD = '/tmp/thc_stuck'
t.QTUMD = os.environ.get('HEMPCOIND', t.QTUMD)
rpc = t.rpc
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def start():
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-printtoconsole=0', '-staking=0', '-thcclaimlastblock=110', '-thcsunsetheight=0', '-thcoutputsendheight=2600',
            '-fallbackfee=0.0045', '-walletrbf=1']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def vsize_of(txid):
    return rpc('getmempoolentry', txid)['vsize']


def feerate(txid):
    e = rpc('getmempoolentry', txid)
    return e['fees']['base'] * 1e8 / e['vsize']


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner'); rpc('createwallet', 'r')
        W, M, R = w('w'), w('miner'), w('r')
        rpc('generatetoaddress', 2200, M('getnewaddress', '', 'legacy'))
        vaults = [W('getnewvaultaddress', 'vault') for _ in range(5)]
        M('sendmany', '', {v: 50 for v in vaults})
        rpc('generatetoaddress', 1, M('getnewaddress'))
        # low fee vault payment: 3 vault coins
        dest = R('getnewvaultaddress', 'in')
        tx = W('sendtoaddress', dest, 120, '', '', False, True, None, 'unset', None, 450)   # 450 sat/vB (THC minimum is 400), replaceable
        d = rpc('getrawtransaction', tx, True)
        n_in = len(d['vin'])
        check('low fee payment spends vault coins', all(len(i.get('txinwitness', [])) == 2 for i in d['vin']), f'{n_in} vault inputs')
        fr0 = feerate(tx)
        check('wallet sized the low fee for vault inputs', 445 <= fr0 <= 470, f'{fr0:.2f} sat/vB at {vsize_of(tx)} vB')
        # bump fee
        try:
            b = W('bumpfee', tx, {'fee_rate': 900})
            new = b['txid']; err = ''
        except RuntimeError as e:
            new = None; err = str(e)
        check('bump fee works with vault coins', new is not None, err[:120] if err else f'new txid {new[:16]}...')
        if new:
            fr1 = feerate(new)
            check('bumped payment pays the asked fee rate (vault sized)', 890 <= fr1 <= 940, f'{fr1:.2f} sat/vB at {vsize_of(new)} vB')
            check('old payment replaced in the mempool', tx not in rpc('getrawmempool'))
            nd = rpc('getrawtransaction', new, True)
            ok_change = all(o['scriptPubKey']['hex'].startswith('5220') for o in nd['vout'])
            check('bumped payment still pays only vaults (change to a vault)', ok_change)
            tx = new
        # child pays for parent: recipient spends the unconfirmed vault output with a high fee
        try:
            child = R('send', {R('getnewvaultaddress', 'c'): 119}, None, 'unset', 3000, {'add_inputs': True, 'include_unsafe': True})
            ctx = child.get('txid'); cerr = '' if ctx else str(child)
        except RuntimeError as e:
            ctx = None; cerr = str(e)
        check('child pays for parent from an unconfirmed vault coin', ctx is not None, cerr[:120] if cerr else '')
        if ctx:
            pk = rpc('getmempoolentry', ctx)
            pkg_rate = (pk['fees']['ancestor'] * 1e8) / pk['ancestorsize']
            check('parent and child together pay a high rate', pkg_rate > 1500, f'{pkg_rate:.1f} sat/vB package')
        rpc('generatetoaddress', 1, M('getnewaddress'))
        check('both confirm in the next block', len(rpc('getrawmempool')) == 0)
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
