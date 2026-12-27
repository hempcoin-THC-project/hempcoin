#!/usr/bin/env python3
"""One unlock, bulk staking start for wallets with thousands of vault addresses (build 21 step 2, Dec 27 2026).

Checks that the staker takes thousands of vault keys at once quickly, that adding the same keys again is quick and
adds nothing, and that new vault addresses made while staking runs (as after a big claim) join with one more call,
which the THC Tools page now makes by itself after Open My Old Wallet and Protect your coins.
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18994; t.DD = '/tmp/thc_bulk_stake'
t.QTUMD = os.environ.get('HEMPCOIND', t.QTUMD)
rpc = t.rpc
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def start():
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-fallbackfee=0.01', '-printtoconsole=0', '-staking=0', '-thcclaimlastblock=110', '-thcsunsetheight=0',
            '-thcoutputsendheight=2600', '-rpcservertimeout=600']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = w('w'), w('miner')
        rpc('generatetoaddress', 2200, M('getnewaddress', '', 'legacy'))
        # 3,000 vault addresses, coins on every 10th, like a holder after a big one to one claim
        addrs = [W('getnewvaultaddress', 'vault') for _ in range(3000)]
        for i in range(0, 3000, 1000):
            M('sendmany', '', {a: 0.1 for a in addrs[i:i + 1000:10]})
        rpc('generatetoaddress', 1, M('getnewaddress'))
        seeds = W('getvaultstakingseeds', True)
        check('one call returns keys for every vault address (held and unused)', len(seeds) >= 3000, f'{len(seeds)} keys')
        t0 = time.time(); rpc('startvaultstaking', seeds); t1 = time.time() - t0
        info = rpc('getvaultstakinginfo')
        check('staker takes 3,000+ keys at once, fast', info['running'] and info['vaults'] == len(seeds) and t1 < 60, f'{info["vaults"]} vaults in {t1:.1f} s')
        t0 = time.time(); rpc('startvaultstaking', seeds); t2 = time.time() - t0
        check('adding the same keys again adds nothing and is quick', rpc('getvaultstakinginfo')['vaults'] == len(seeds) and t2 < 30, f'{t2:.1f} s')
        # new addresses after staking started (as a claim does), funded
        more = [W('getnewvaultaddress', 'vault') for _ in range(500)]
        M('sendmany', '', {a: 0.1 for a in more})
        rpc('generatetoaddress', 1, M('getnewaddress'))
        seeds2 = W('getvaultstakingseeds', True)
        rpc('startvaultstaking', seeds2)
        info2 = rpc('getvaultstakinginfo')
        have = set(info2.get('addresses', []))
        check('new vault addresses join the running staker with one more call', all(a in have for a in more) if have else info2['vaults'] >= len(seeds) + 500,
              f'{info2["vaults"]} vaults')
        rpc('stopvaultstaking')
        check('stop clears the staker', not rpc('getvaultstakinginfo')['running'])
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
