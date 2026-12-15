#!/usr/bin/env python3
"""Restore from the 24 words finds every vault coin, even after heavy use.

V1  300 sends, each with vault change at a new change address (far past the 100 address look ahead)
V2  coins on receive addresses handed out in order (Receive, Payment Link, Move Into My Vault)
V3  a payment to a receive address handed out after 150 unused ones (a gap bigger than the look ahead)
V4  restore the 24 words into a blank wallet, rescan: same vault balance and same coins
V5  the restored wallet can spend, and its next addresses do not reuse old ones
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.QTUMD = os.environ.get('HEMPCOIND', t.QTUMD)
t.PORT = 18986; t.DD = '/tmp/thc_vault_restore'
rpc = t.rpc
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def start():
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-thcclaimlastblock=0', '-thcsunsetheight=0']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def vault_coins(W):
    out = {}
    for c in W('listunspent', 0):
        if rpc('validateaddress', c['address']).get('witness_version') == 2:
            out[(c['txid'], c['vout'])] = c['amount']
    return out


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'a'); rpc('createwallet', 'm')
        A, M = w('a'), w('m')
        mine = lambda n=1: rpc('generatetoaddress', n, M('getnewaddress', '', 'legacy'))
        mine(2200)
        # fund A's vault with 20 coins
        M('sendmany', '', {A('getnewvaultaddress', f'fund{i}'): 5000 for i in range(20)})
        mine()
        out = M('getnewaddress', '', 'legacy')

        # V1: 300 sends, each change to a new vault change address
        for i in range(300):
            A('sendtoaddress', out, 1)
            if i % 25 == 24: mine()
        mine()
        info = A('getvaultinfo')
        check('V1 300 sends made 300+ vault change addresses', info.get('next_change_index', 0) >= 300, str(info.get('next_change_index')))

        # V2: receive addresses used in order
        for i in range(40):
            M('sendtoaddress', A('getnewvaultaddress', f'r{i}'), 2)
        mine()
        # V3: 150 addresses handed out and never used, then the 151st gets paid
        for i in range(150):
            A('getnewvaultaddress', f'unused{i}')
        far = A('getnewvaultaddress', 'after the gap')
        M('sendtoaddress', far, 77)
        mine()
        check('V2/V3 set up', A('getreceivedbyaddress', far) == 77)

        before = vault_coins(A)
        bal_a = sum(before.values())
        words = A('getvaultphrase')

        # V4: restore into a blank wallet
        rpc('createwallet', 'b', False, True)   # disable_private_keys=False, blank=True
        B = w('b')
        B('restorevaultphrase', words)
        B('rescanblockchain')
        after = vault_coins(B)
        bal_b = sum(after.values())
        missing = set(before) - set(after)
        miss_amt = sum(before[k] for k in missing)
        check('V4 restored wallet has the same vault balance', abs(bal_a - bal_b) < 1e-8, f'{bal_a} vs {bal_b}, missing {len(missing)} coins = {miss_amt} THC')
        check('V4b the coin paid after the 150 address gap was found', any(abs(v - 77) < 1e-8 for k, v in after.items()),
              'not found' if not any(abs(v - 77) < 1e-8 for v in after.values()) else '')
        # V5: spend and fresh addresses
        try:
            tx = B('sendtoaddress', out, 10); mine()
            ok = B('gettransaction', tx)['confirmations'] >= 1
        except RuntimeError as e:
            ok = False; print('   spend error:', e)
        check('V5 the restored wallet can spend vault coins', ok)
        nb = B('getnewvaultaddress', 'new')
        used = {c['address'] for c in A('listunspent', 0)} | {far}
        check('V5b a new address from the restored wallet is not one already used', nb not in used and nb != far)
    finally:
        try: rpc('stop')
        except Exception: pass
        try: p.wait(60)
        except Exception: p.kill()
    print(f'\n{sum(results)}/{len(results)} passed', flush=True)
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
