#!/usr/bin/env python3
"""Vault record upgrade (build 22, Dec 28 2026): the vault record goes from version 2 to 3 (adds hash vaults).

A wallet made by build 21 must open in build 22 with its vault addresses and coins intact and gain hash vaults.
Going back, build 21 must still open a wallet that build 22 has written.
Needs OLD_HEMPCOIND (build 21 node) and HEMPCOIND (build 22 node).
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18998; t.DD = '/tmp/thc_meta_upgrade'
NEW = os.environ.get('HEMPCOIND', t.QTUMD)
OLD = os.environ['OLD_HEMPCOIND']
rpc = t.rpc
results = []


def check(name, ok, detail=''):
    results.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def w(name):
    return lambda method, *p: rpc(method, *p, wallet=name)


def start(binary):
    args = [binary, '-regtest', f'-datadir={t.DD}', f'-rpcport={t.PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
            '-printtoconsole=0', '-staking=0', '-thcclaimlastblock=110', '-thcsunsetheight=0', '-thcoutputsendheight=2600',
            '-fallbackfee=0.0045']
    p = subprocess.Popen(args)
    for _ in range(120):
        try: rpc('getblockcount'); return p
        except Exception: time.sleep(1)
    raise RuntimeError('node did not start')


def stop(p):
    try: rpc('stop')
    except Exception: pass
    p.wait(timeout=120)


def main():
    shutil.rmtree(t.DD, ignore_errors=True); os.makedirs(t.DD)
    p = start(OLD)
    try:
        rpc('createwallet', 'w'); rpc('createwallet', 'miner')
        W, M = w('w'), w('miner')
        rpc('generatetoaddress', 2200, M('getnewaddress', '', 'legacy'))
        z = W('getnewvaultaddress', 'old')
        M('sendtoaddress', z, 12); rpc('generatetoaddress', 1, M('getnewaddress'))
        phrase_old = W('getvaultphrase')
    finally:
        stop(p)
    p = start(NEW)
    try:
        for n in ('w', 'miner'):
            try: rpc('loadwallet', n)
            except RuntimeError: pass
        W, M = w('w'), w('miner')
        check('build 22 opens the build 21 wallet with its vault coin', abs(W('getbalances')['mine']['trusted'] - 12) < 1e-8)
        check('the old vault address is still this wallet\'s', W('getaddressinfo', z)['ismine'])
        check('the 24 words are unchanged', W('getvaultphrase') == phrase_old)
        h = W('getnewhashvaultaddress', 'new')
        check('the upgraded wallet makes hash vault addresses', rpc('validateaddress', h).get('witness_version') == 3, h)
        M('sendtoaddress', h, 4); rpc('generatetoaddress', 1, M('getnewaddress'))
        z2 = W('getnewvaultaddress')
        check('normal vault addresses keep working after the upgrade', W('getaddressinfo', z2)['ismine'])
    finally:
        stop(p)
    p = start(OLD)
    try:
        for n in ('w', 'miner'):
            try: rpc('loadwallet', n)
            except RuntimeError: pass
        W = w('w')
        ok = True; detail = ''
        try:
            bal = W('getbalances')['mine']['trusted']
            detail = f'{bal} THC visible to build 21'
        except RuntimeError as e:
            ok = False; detail = str(e)[:100]
        check('build 21 still opens a wallet written by build 22', ok, detail)
        if ok:
            check('build 21 still sees the normal vault coin', bal >= 12 - 1e-8, f'{bal}')
            z3 = W('getnewvaultaddress')
            check('build 21 can still make vault addresses in it', W('getaddressinfo', z3)['ismine'])
    finally:
        stop(p)
    p = start(NEW)
    try:
        try: rpc('loadwallet', 'w')
        except RuntimeError: pass
        W = w('w')
        check('back on build 22 the hash vault coin is still there', any(c['scriptPubKey'].startswith('5320') and abs(c['amount'] - 4) < 1e-8 for c in W('listunspent')))
    finally:
        stop(p)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
