#!/usr/bin/env python3
"""The vault staker follows new blocks instead of reading the whole coin set (build 22, Dec 28 2026).

Before: every 20 blocks (and after each staked block) the staker read every coin on the chain and flushed the coin
cache to disk. At mainnet size (690,127 carried over addresses and more) that is slow and wears the disk.
Now: one full scan at start, after the vault list changes, after a reorg and once a day; in between it reads each
new block.

F1 one full scan at start finds the vault's coins
F2 a new payment to the vault joins the list from the block, with no full scan
F3 spent coins leave the list from the block, with no full scan (staked blocks: test_vault_staking)
F4 the staker's list always matches the real coin set (scantxoutset)
F5 a reorg makes it scan in full once, and the list still matches
F6 50 more blocks: still no full scan (before, that was 2 or 3)
Usage: HEMPCOIND=/path/to/qtumd python3 test_staker_follows_blocks.py
"""
import os, sys, time, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)


def wait(f, timeout=300):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if f(): return True
        except Exception:
            pass
        time.sleep(1)
    return False


def main():
    (a,) = t.fresh(['A'])
    a.extra = list(getattr(a, 'extra', [])) + ['-txindex']
    a.start()
    try:
        t.ensure_wallet(a)
        mine = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2100, mine, 10_000_000)
        v = a.rpc('createquantumvault')
        for _ in range(6):
            a.rpc('sendtoaddress', v['address'], 5000, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        a.rpc('generatetoaddress', 2005, mine, 10_000_000)

        def real():
            return a.rpc('scantxoutset', 'start', [f"addr({v['address']})"])['unspents']

        def info():
            return a.rpc('getvaultstakinginfo')

        a.rpc('startvaultstaking', [v['seed']])
        ok = wait(lambda: info()['coins'] == 6)
        f0 = info()['full_scans']
        t.check('F1 one full scan at start finds the vault coins', ok and f0 == 1, f"coins {info()['coins']} scans {f0}")

        a.rpc('sendtoaddress', v['address'], 1000, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        ok = wait(lambda: info()['coins'] >= 7, 60)
        t.check('F2 a new payment joins from the block, no full scan', ok and info()['full_scans'] == f0, f"coins {info()['coins']} scans {info()['full_scans']}")

        # Spent coins must leave the list: move everything out of the vault (as a staked or swept coin would leave).
        a.rpc('sweepquantumvault', v['seed'], a.rpc('getnewaddress', '', 'legacy', wallet='w'))
        a.rpc('generatetoaddress', 1, mine, 10_000_000)
        ok = wait(lambda: info()['coins'] == 0, 60)
        t.check('F3 spent coins leave the list from the block, no full scan', ok and info()['full_scans'] == f0,
                f"coins {info()['coins']} scans {info()['full_scans']}")
        for _ in range(3):
            a.rpc('sendtoaddress', v['address'], 2000, wallet='w')
        a.rpc('generatetoaddress', 1, mine, 10_000_000)

        def matches():
            # compare after the staker caught up with the tip (it checks about once a second)
            time.sleep(3)
            return info()['coins'] == len(real())
        t.check('F4 the staker list matches the real coin set', wait(matches, 60), f"staker {info()['coins']} real {len(real())}")

        # Reorg: drop the tip block and build a different chain on its parent.
        a.rpc('invalidateblock', a.rpc('getbestblockhash'))
        other = a.rpc('getnewaddress', '', 'legacy', wallet='w')
        a.rpc('generatetoaddress', 2, other, 10_000_000)
        ok = wait(lambda: info()['full_scans'] > f0, 60)
        f1 = info()['full_scans']
        t.check('F5 a reorg makes it scan in full once and the list still matches', ok and wait(matches, 60),
                f"scans {f0} -> {f1}, staker {info()['coins']} real {len(real())}")

        for _ in range(5):
            a.rpc('generatetoaddress', 10, mine, 10_000_000)
            time.sleep(1.5)
        t.check('F6 50 more blocks: no more full scans (before: one every 20 blocks)', info()['full_scans'] == f1 and wait(matches, 60),
                f"scans {info()['full_scans']}")
    finally:
        a.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
