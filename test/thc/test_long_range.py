#!/usr/bin/env python3
"""Long range attack test (regtest, -thccheckpointspan=50 so it runs fast; mainnet uses 2,000).

An attacker who builds a secret chain that splits off deeper than the span, even with more total work,
must not be able to rewrite history on a node that already follows the honest chain.

L1 control: a competing chain that splits 20 blocks back (inside the span) with more work is accepted
L2 attack: a competing chain that splits 80 blocks back (past the span) with far more work is refused
L3 the honest node still refuses it after a restart
L4 a brand new node with no history follows the chain it is shown first and is not stuck
Usage: HEMPCOIND=/path/to/qtumd python3 test_long_range.py
"""
import os, sys, time, importlib.util
spec = importlib.util.spec_from_file_location('t', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'thc_regtest.py'))
t = importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
t.BIN = os.environ.get('HEMPCOIND', t.BIN)
t.ROOT = '/tmp/thcLR'
SPAN = 50


def nodes():
    import shutil
    shutil.rmtree(t.ROOT, ignore_errors=True); os.makedirs(t.ROOT)
    a, b = t.Node('A', 40, [f'-thccheckpointspan={SPAN}']), t.Node('B', 41, [f'-thccheckpointspan={SPAN}'])
    a.start(); b.start()
    t.ensure_wallet(a); t.ensure_wallet(b)
    return a, b


def mine(n, k):
    addr = n.rpc('getnewaddress', '', 'legacy', wallet='w')
    n.rpc('generatetoaddress', k, addr, 10_000_000)


def sync_to(a, b, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if a.rpc('getbestblockhash') == b.rpc('getbestblockhash'): return True
        time.sleep(1)
    return False


def split_and_race(a, b, depth_a, depth_b, attacker_after_checkpoint=False):
    mine(a, 200)
    b.connect(a)
    assert sync_to(a, b), 'base did not sync'
    a.disconnect_all(); b.disconnect_all(); time.sleep(2)
    fork = a.height()
    mine(a, depth_a)
    if attacker_after_checkpoint:
        # Stamp every attacker block after the honest checkpoint block, so the time rule ("older-than-checkpoint")
        # can not refuse it and only the height rule is left.
        t.set_mock([b], a.tip_time() + 120)
    mine(b, depth_b)
    honest_tip = a.rpc('getbestblockhash'); attack_tip = b.rpc('getbestblockhash')
    # Quickly mined blocks carry timestamps ahead of the real clock. Move both clocks past every block so the
    # only rule that can refuse the other chain is the rewrite limit itself (not "time too new").
    t.set_mock([a, b], max(a.tip_time(), b.tip_time()) + 60)
    b.connect(a)
    time.sleep(15)
    return fork, honest_tip, attack_tip


def main():
    a, b = nodes()
    try:
        fork, honest, attack = split_and_race(a, b, 20, 30)
        t.check('L1 control: a heavier chain splitting 20 blocks back (inside the span) is accepted',
                a.rpc('getbestblockhash') == attack, f'fork at {fork}, A height {a.height()}')
    finally:
        a.stop(); b.stop()

    a, b = nodes()
    try:
        fork, honest, attack = split_and_race(a, b, 80, 150)
        work_a = int(a.rpc('getblockheader', honest)['chainwork'], 16)
        work_b = int(b.rpc('getblockheader', attack)['chainwork'], 16)
        t.check('L2 attack: a much heavier chain splitting 80 blocks back (past the span) is refused',
                a.rpc('getbestblockhash') == honest and work_b > work_a,
                f'fork at {fork}, honest {a.height()} blocks, attacker chain {b.height()} blocks with more work')
        a.stop(); a.start()
        b.connect(a); time.sleep(10)
        t.check('L3 still refused after the honest node restarts', a.rpc('getbestblockhash') == honest)
        # L4: a new node shown the attacker chain first follows it (it has no history to protect); this is why
        # new nodes rely on seed nodes and checkpoints, and why the span is 2,000 blocks on mainnet.
        c = t.Node('C', 42, [f'-thccheckpointspan={SPAN}']); c.start()
        c.connect(b)
        t.check('L4 a brand new node syncs (not stuck) when shown a chain', sync_to(c, b, 90), f'C height {c.height()}')
        c.stop()
    finally:
        a.stop(); b.stop()

    a, b = nodes()
    try:
        fork, honest, attack = split_and_race(a, b, 80, 150, attacker_after_checkpoint=True)
        t.check('L5 attack stamped after the checkpoint (only the height rule applies) is still refused',
                a.rpc('getbestblockhash') == honest, f'fork at {fork}, attacker chain {b.height()} blocks')
    finally:
        a.stop(); b.stop()
    bad = [r for r in t.RESULTS if not r[1]]
    t.log(f'{len(t.RESULTS) - len(bad)} passed, {len(bad)} failed')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
