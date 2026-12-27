#!/usr/bin/env python3
"""Save disk space (pruning) is safe for THC (build 21 step 3, Dec 27 2026).

THC allows chain rewrites up to 2,000 blocks. A pruned node must still hold the blocks and undo data to roll back that
far, so THC keeps at least 2,100 blocks from the tip (Bitcoin Core keeps 288). This test prunes as hard as allowed and
then rolls back 1,000 blocks and builds a longer chain.
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18995; t.DD = '/tmp/thc_prune_keep'
t.QTUMD = os.environ.get('HEMPCOIND', t.QTUMD)
rpc = t.rpc
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def start():
    args = [t.QTUMD, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-printtoconsole=0', '-staking=0', '-prune=1', '-fastprune', '-rpcservertimeout=600']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start()
    try:
        rpc('createwallet', 'w')
        a = rpc('getnewaddress', '', 'legacy', wallet='w')
        for _ in range(8):
            rpc('generatetoaddress', 500, a)
        tip = rpc('getblockcount')
        pruned_to = rpc('pruneblockchain', tip)
        info = rpc('getblockchaininfo')
        check('node is pruned and really deleted old blocks', info['pruned'] and info['pruneheight'] > 0, f'prune height {info["pruneheight"]} of {tip}')
        check('at least 2,100 blocks kept from the tip', tip - info['pruneheight'] >= 2100, f'{tip - info["pruneheight"]} kept')
        # roll back 1,000 blocks (within the 2,000 block rewrite limit) and build a longer chain
        back = rpc('getblockhash', tip - 999)
        rpc('invalidateblock', back)
        check('pruned node rolled back 1,000 blocks', rpc('getblockcount') == tip - 1000, f'height {rpc("getblockcount")}')
        rpc('generatetoaddress', 1001, rpc('getnewaddress', '', 'legacy', wallet='w'))
        check('pruned node follows the new longer chain', rpc('getblockcount') == tip + 1, f'height {rpc("getblockcount")}')
        rpc('reconsiderblock', back)
        check('node stays on the longer chain after the old branch is allowed again', rpc('getblockcount') >= tip + 1)
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
