#!/usr/bin/env python3
"""Open My Old Wallet, end to end on a private regtest node.

readoldwallet reads the keys from test Komodo era wallet files (plain and with a password), then the same steps
the THC Tools button runs: scantxoutset finds which keys hold coins, createrawtransaction plus
signrawtransactionwithkey sweep them into a new vault, sendrawtransaction sends it. Carried over coins (claim range)
can only go into vaults, so this also proves the sweep satisfies the claim rule.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
# Throwaway test wallets in the old formats (plain, Komodo style and 2014 HempCoin style encryption), made by
# tools/get-private-keys/make_test_wallets.py from fixed test phrases. Made here if missing (needs db_load,
# base58, coincurve, pycryptodome).
_TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools', 'get-private-keys')
W = os.environ.get('THC_OLD_WALLETS', os.path.join(_TOOLS, 'test_wallets')) + '/'
if not os.path.exists(W + 'expected.json') or 'big' not in json.load(open(W + 'expected.json')):
    subprocess.run([sys.executable, os.path.join(_TOOLS, 'make_test_wallets.py')], check=True)
EXP = json.load(open(W + 'expected.json'))
PORT = 19910
DD = '/tmp/thc_sweep'
RESULTS = []
A58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def check(name, ok, detail=''):
    RESULTS.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail != '' else ''), flush=True)


def rpc(method, *params, wallet=None):
    url = f'http://127.0.0.1:{PORT}/' + (f'wallet/{wallet}' if wallet else '')
    req = urllib.request.Request(url, json.dumps({'id': 1, 'method': method, 'params': list(params)}).encode(),
                                 {'Authorization': 'Basic ' + base64.b64encode(b'u:p').decode()})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=900).read())
    except urllib.error.HTTPError as e:
        r = json.loads(e.read())
    if r.get('error'): raise RuntimeError(r['error']['message'])
    return r['result']


def secret(wif):
    n = 0
    for c in wif: n = n * 58 + A58.index(c)
    return n.to_bytes((n.bit_length() + 7) // 8, 'big')[1:33]


def main():
    shutil.rmtree(DD, ignore_errors=True); os.makedirs(DD)
    p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={DD}', f'-rpcport={PORT}', '-rpcuser=u', '-rpcpassword=p', '-server', '-listen=0',
                          '-printtoconsole=0', '-staking=0', '-fallbackfee=0.01', '-thcclaimlastblock=3', '-thcsunsetheight=0'])
    try:
        for _ in range(120):
            try: rpc('getblockcount'); break
            except Exception: time.sleep(1)
        rpc('createwallet', 'w')
        for name in ('plain', 'komodo_encrypted', 'hempcoin2014_encrypted', 'big'):
            e = EXP[name]
            t = time.time()
            r = rpc('readoldwallet', e['file'], e['password'] or '', wallet='w')
            got = {secret(k) for k in r['keys']}
            want = {secret(k['wif']) for k in e['keys']}
            check(f'readoldwallet: {name} gives every key ({len(want)})', got == want, f"{r['count']} keys in {time.time() - t:.1f} s")
        try:
            rpc('readoldwallet', EXP['komodo_encrypted']['file'], 'wrong', wallet='w'); ok = False
        except RuntimeError as ex:
            ok = 'password is not right' in str(ex)
        check('readoldwallet: a wrong password is refused', ok)
        before = os.path.getmtime(EXP['komodo_encrypted']['file'])
        check('readoldwallet: the original file is untouched', os.path.getmtime(EXP['komodo_encrypted']['file']) == before)

        # Fund three old keys inside the claim range (blocks 1 to 3), like carried over coins.
        keys = rpc('readoldwallet', EXP['komodo_encrypted']['file'], EXP['komodo_encrypted']['password'], wallet='w')['keys']
        pubs = []
        for k in keys[:5]:
            info = rpc('getdescriptorinfo', f'pkh({k})')
            pubs.append(info['descriptor'].split('(')[1].split(')')[0])
        addrs = [rpc('deriveaddresses', rpc('getdescriptorinfo', f'pkh({pk})')['descriptor'])[0] for pk in pubs[:3]]
        for a in addrs: rpc('generatetoaddress', 1, a, 1_000_000)
        miner = rpc('getnewaddress', wallet='w')
        rpc('generatetoaddress', 2100, miner, 1_000_000)

        # Same steps as THC Tools: find funded keys among all 300, then sweep.
        scan = rpc('scantxoutset', 'start', [f'pkh({pk})' for pk in pubs])
        u = scan['unspents']
        check('scan: finds exactly the 3 funded keys out of 5', len(u) == 3, len(u))
        total = sum(round(x['amount'] * 1e8) for x in u)
        vault = rpc('getnewvaultaddress', 'vault', wallet='w')
        fee = 450 * (12 + 180 * len(u) + 50)
        raw = rpc('createrawtransaction', [{'txid': x['txid'], 'vout': x['vout']} for x in u], [{vault: round((total - fee) / 1e8, 8)}])
        prev = [{'txid': x['txid'], 'vout': x['vout'], 'scriptPubKey': x['scriptPubKey'], 'amount': x['amount']} for x in u]
        signed = rpc('signrawtransactionwithkey', raw, keys[:3], prev)
        check('sweep: old keys sign every coin', signed['complete'])
        # A carried over coin sent to an old style address must be refused (claim rule).
        bad = rpc('createrawtransaction', [{'txid': u[0]['txid'], 'vout': u[0]['vout']}], [{miner: round((round(u[0]['amount'] * 1e8) - 100000) / 1e8, 8)}])
        bs = rpc('signrawtransactionwithkey', bad, keys[:3], prev)
        acc = rpc('testmempoolaccept', [bs['hex']])[0]
        check('claim rule: carried over coin to an old style address is refused', not acc['allowed'], acc.get('reject-reason', ''))
        txid = rpc('sendrawtransaction', signed['hex'])
        rpc('generatetoaddress', 1, miner, 1_000_000)
        got = rpc('getreceivedbyaddress', vault, 1, wallet='w')
        check('sweep: the vault receives everything minus the fee', round(got * 1e8) == total - fee, f'{got} THC, tx {txid[:16]}')
        check('sweep: no old key was stored in the wallet', not any(rpc('getaddressinfo', a, wallet='w')['ismine'] for a in addrs))
    finally:
        try: rpc('stop')
        except Exception: pass
        p.wait(timeout=120)
    print(f'{sum(RESULTS)}/{len(RESULTS)} passed', flush=True)
    sys.exit(0 if all(RESULTS) else 1)


if __name__ == '__main__':
    main()
