#!/usr/bin/env python3
"""Node data tests for vault staked blocks: the 3.7 KB quantum block signatures are kept in the block index
database, not in memory (LoadOffloadedBlockSig throws if one is missing). Check they survive restarts,
-reindex, -reindex-chainstate, a hard kill while staking, and that a brand new node can sync every header
and block from a node that just restarted."""
import os, signal, sys, time, importlib.util
import importlib.util, os as _os
spec = importlib.util.spec_from_file_location('t', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'thc_regtest.py')); t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)


def main():
    a, b, c = t.fresh(['A', 'B', 'C'])
    now = int(time.time())
    a.start(mock=now)
    try:
        addr = t.base_chain(a, 600)
        v = t.fund_vault(a, addr)
        a.rpc('generatetoaddress', 505, addr, 10_000_000)
        ok, n = t.stake_blocks(a, v['seed'], 6, timeout=600)
        t.check('setup: A made vault staked blocks', ok, f'{n} staked, height {a.height()}')
        tip, h = a.rpc('getbestblockhash'), a.height()

        tt = a.rpc('getblockheader', tip)['time']
        a.stop(); a.start(mock=tt + 60)
        t.check('restart: same tip after a normal restart', a.rpc('getbestblockhash') == tip)

        # a brand new node syncs every header and block, including the quantum signatures, from the restarted node
        b.start(mock=a.rpc('getblockheader', tip)['time'] + 60); b.connect(a)
        ok = t.walk([a, b], lambda: b.rpc('getbestblockhash') == tip, timeout=300)
        t.check('new node syncs all vault staked blocks from a restarted node', ok, f'B {b.height()} of {h}')

        # hard kill while staking, then restart
        a.rpc('startvaultstaking', [v['seed']])
        t.walk([a, b], lambda: a.height() >= h + 3, timeout=300)
        a.proc.send_signal(signal.SIGKILL); a.proc.wait(); a.proc = None
        a.start(mock=b.rpc('getblockheader', b.rpc('getbestblockhash'))['time'] + 60); a.connect(b)
        ok = t.walk([a, b], lambda: a.rpc('getbestblockhash') == b.rpc('getbestblockhash'), timeout=300, lead=b)
        t.check('hard kill while staking: node restarts and agrees with its peer', ok, f'A {a.height()} B {b.height()}')
        try: a.rpc('stopvaultstaking')
        except Exception: pass
        tip, h = b.rpc('getbestblockhash'), b.height()

        for flag in ('-reindex-chainstate', '-reindex'):
            a.stop(); a.start(mock=b.rpc('getblockheader', tip)['time'] + 60, more=[flag])
            t.walk([a], lambda: a.rpc('getbestblockhash') == tip, timeout=600, lead=b)
            t.check(f'{flag}: rebuilds to the same tip', a.rpc('getbestblockhash') == tip, f'A {a.height()} of {h}')
            a.stop(); a.start(mock=b.rpc('getblockheader', tip)['time'] + 60)
            c_tip = a.rpc('getbestblockhash')
            t.check(f'{flag}: plain restart afterwards keeps the tip', c_tip == tip)

        # a second new node syncs from the reindexed node (signatures must be readable after reindex)
        c.start(mock=b.rpc('getblockheader', tip)['time'] + 60); c.connect(a)
        ok = t.walk([a, c], lambda: c.rpc('getbestblockhash') == tip, timeout=300)
        t.check('new node syncs everything from a reindexed node', ok, f'C {c.height()} of {h}')
        for n_ in (a, b, c):
            t.check(f'{n_.name}: no missing signature errors in the log', n_.log_count('could not read an offloaded block signature') == 0)
    finally:
        for n_ in (a, b, c): n_.stop()
        t.log(f'{sum(1 for r in t.RESULTS if r[1])} passed, {sum(1 for r in t.RESULTS if not r[1])} failed')


def a_mock(a, h):
    return int(time.time()) if False else a.rpc('getblockheader', a.rpc('getblockhash', h))['time'] + 60 if a.proc else 0


if __name__ == '__main__':
    main()
