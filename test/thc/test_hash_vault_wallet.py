#!/usr/bin/env python3
"""Wallet held hash vaults from the 24 words (build 22 step 2, Dec 28 2026).

getnewhashvaultaddress gives thc1r (SLH-DSA-SHA2-128s) addresses derived from the wallet's vault master seed under
"THC hash vault key v1". Checks: the address is a witness v3 hash vault of this wallet; its coins count in the balance
and show in listunspent; normal sends leave them out; a send that picks them (Coin Control) signs and pays a fee sized
for a 7,856 byte signature; sendall moves them back; and a new wallet restored from the 24 words finds them.
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_script_cold_canary as t

t.PORT = 18997; t.DD = '/tmp/thc_hash_wallet'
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
            '-fallbackfee=0.0045', '-rpcservertimeout=600']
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
        h1 = W('getnewhashvaultaddress', 'savings')
        info = rpc('validateaddress', h1)
        check('new hash vault address is witness version 3 (thc1r)', info.get('witness_version') == 3 and len(info.get('witness_program', '')) == 64, h1)
        check('it belongs to this wallet', W('getaddressinfo', h1)['ismine'])
        h2 = W('getnewhashvaultaddress')
        check('each call gives a different hash vault address', h2 != h1)
        z = W('getnewvaultaddress', 'normal')
        M('sendtoaddress', h1, 30); M('sendtoaddress', z, 5)
        rpc('generatetoaddress', 1, M('getnewaddress'))
        bal = W('getbalances')['mine']['trusted']
        check('hash vault coins count in the balance', abs(bal - 35) < 1e-8, f'{bal} THC')
        lu = W('listunspent')
        hc = [c for c in lu if c['scriptPubKey'].startswith('5320')]
        check('listunspent shows the hash vault coin', len(hc) == 1 and abs(hc[0]['amount'] - 30) < 1e-8)
        dest = M('getnewaddress', '', 'legacy')
        try:
            W('sendtoaddress', dest, 10); normal = 'sent'
        except RuntimeError as e:
            normal = str(e)
        check('normal send leaves hash vault coins out (10 THC from 5 THC of normal coins fails)', 'nsufficient' in normal, normal[:80])
        # pick the hash vault coin (Coin Control)
        r = W('send', {dest: 10}, None, 'unset', 450, {'inputs': [{'txid': hc[0]['txid'], 'vout': hc[0]['vout']}], 'add_inputs': False})
        txid = r.get('txid')
        check('a send that picks the hash vault coin signs and goes out', bool(txid) and r.get('complete'))
        e = rpc('getmempoolentry', txid)
        rate = e['fees']['base'] * 1e8 / e['vsize']
        d = rpc('getrawtransaction', txid, True)
        wit = d['vin'][0]['txinwitness']
        check('the input carries an SLH-DSA signature (7,856 bytes) and key (32 bytes)', len(wit) == 2 and len(wit[0]) // 2 == 7856 and len(wit[1]) // 2 == 32)
        check('fee is sized for the hash vault input (asked 450 sat/vB)', 445 <= rate <= 470, f'{rate:.1f} sat/vB at {e["vsize"]} vB')
        chg = [o for o in d['vout'] if o['scriptPubKey'].get('address') != dest]
        check('change goes to a normal vault', all(o['scriptPubKey']['hex'].startswith('5220') for o in chg), f'{len(chg)} change')
        rpc('generatetoaddress', 1, M('getnewaddress'))
        # sendall back from a hash vault
        M('sendtoaddress', h2, 7); rpc('generatetoaddress', 1, M('getnewaddress'))
        hc2 = [c for c in W('listunspent') if c['scriptPubKey'].startswith('5320')]
        back = W('getnewvaultaddress', 'vault')
        r2 = W('sendall', [back], None, 'unset', None, {'inputs': [{'txid': c['txid'], 'vout': c['vout']} for c in hc2]})
        rpc('generatetoaddress', 1, M('getnewaddress'))
        left = [c for c in W('listunspent') if c['scriptPubKey'].startswith('5320')]
        check('sendall moves every hash vault coin back to a normal vault', r2.get('complete') and not left)
        # restore from the 24 words into a new wallet; hash vault funds found again
        M('sendtoaddress', h1, 3); rpc('generatetoaddress', 1, M('getnewaddress'))
        phrase = W('getvaultphrase')
        phrase = phrase['phrase'] if isinstance(phrase, dict) else phrase
        rpc('createwallet', 'restored', False, True)
        R = w('restored')
        R('restorevaultphrase', phrase)
        R('rescanblockchain')
        rc = [c for c in R('listunspent') if c['scriptPubKey'].startswith('5320')]
        check('a wallet restored from the 24 words finds the hash vault coin', len(rc) == 1 and abs(rc[0]['amount'] - 3) < 1e-8, f'{len(rc)} coins')
        check('restored wallet knows the same hash vault address', R('getaddressinfo', h1)['ismine'])
        r3 = R('send', {dest: 1}, None, 'unset', 450, {'inputs': [{'txid': rc[0]['txid'], 'vout': rc[0]['vout']}], 'add_inputs': False})
        check('restored wallet can spend the hash vault coin', bool(r3.get('txid')))
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'\n{sum(results)}/{len(results)} checks passed')
    sys.exit(0 if all(results) else 1)


if __name__ == '__main__':
    main()
