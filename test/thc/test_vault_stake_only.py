#!/usr/bin/env python3
"""Only vault coins stake (mainnet rule nThcVaultStakeOnlyHeight = 1), on two private regtest nodes.

Node A has the rule off and stakes old style coins with the regular wallet staker (an old style block signature).
Node B has the rule on from height H and is connected to A.

Checks
  Before H, B accepts A's old style staked blocks (the rule starts exactly at its height).
  From H, B refuses old style staked blocks: A's chain goes on, B's does not follow it.
  From H, B accepts vault staked blocks (post quantum signed) and keeps going.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
ROOT = '/tmp/thc_vso_test'
AUTH = base64.b64encode(b'u:p').decode()
MAT = 2000
results = []


class Node:
    def __init__(self, name, idx, extra):
        self.port, self.rpcport, self.dd = 19500 + idx * 2, 19501 + idx * 2, f'{ROOT}/{name}'
        os.makedirs(self.dd, exist_ok=True)
        self.p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={self.dd}', f'-port={self.port}', f'-rpcport={self.rpcport}',
                                   '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0', '-listen=1', '-bind=127.0.0.1',
                                   '-fallbackfee=0.01', '-rescuemine=0', '-stakesplittarget=0'] + extra)
        for _ in range(120):
            try: self.rpc('getblockcount'); return
            except Exception: time.sleep(0.5)
        raise RuntimeError(name + ' did not start')

    def rpc(self, method, *params, wallet=None):
        url = f'http://127.0.0.1:{self.rpcport}' + (f'/wallet/{wallet}' if wallet else '')
        req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
        try: out = json.load(urllib.request.urlopen(req, timeout=600))
        except urllib.error.HTTPError as e: out = json.loads(e.read())
        if out.get('error'): raise RuntimeError(out['error']['message'])
        return out['result']

    def stop(self):
        try: self.rpc('stop')
        except Exception: pass
        self.p.wait(timeout=120)


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    H = 2 * MAT + 400
    A = Node('A', 0, ['-staking=1', '-thcvaultstakeonly=0'])
    B = Node('B', 1, ['-staking=0', f'-thcvaultstakeonly={H}'])
    try:
        A.rpc('createwallet', 'w'); B.rpc('createwallet', 'w')
        B.rpc('addnode', f'127.0.0.1:{A.port}', 'add')
        a_addr = A.rpc('getnewaddress', '', 'legacy', wallet='w')
        b_addr = B.rpc('getnewaddress', '', 'legacy', wallet='w')
        v = B.rpc('createquantumvault')
        A.rpc('generatetoaddress', 150, a_addr, 10_000_000)
        A.rpc('generatetoaddress', 150, b_addr, 10_000_000)
        A.rpc('generatetoaddress', MAT + 10, a_addr, 10_000_000)
        for _ in range(60):
            if B.rpc('getblockcount') == A.rpc('getblockcount'): break
            time.sleep(0.5)
        for _ in range(20):   # funded now, mature before H
            B.rpc('sendtoaddress', v['address'], 1000, wallet='w')
        for _ in range(60):
            if len(A.rpc('getrawmempool')) >= 20: break
            time.sleep(0.5)
        A.rpc('generatetoaddress', 1, a_addr, 10_000_000)
        A.rpc('generatetoaddress', H - 30 - A.rpc('getblockcount'), a_addr, 10_000_000)
        t = time.time()
        while time.time() - t < 60 and B.rpc('getblockcount') != A.rpc('getblockcount'): time.sleep(0.5)
        check('setup: both nodes at the same height below H', B.rpc('getbestblockhash') == A.rpc('getbestblockhash'), str(A.rpc('getblockcount')))

        now = A.rpc('getblockheader', A.rpc('getbestblockhash'))['time']

        def step(nodes, until, timeout=600):
            nonlocal now
            t = time.time()
            while time.time() - t < timeout and not until():
                now += 16
                for n in nodes: n.rpc('setmocktime', now)
                time.sleep(0.3)
            return until()

        # Old style staking by A up to H - 1: B follows
        ok = step([A, B], lambda: A.rpc('getblockcount') >= H - 1)
        old_style = []
        for h in range(H - 30, A.rpc('getblockcount') + 1):
            b = A.rpc('getblock', A.rpc('getblockhash', h), 2)
            if len(b['tx']) > 1 and b['tx'][1]['vout'][0].get('value', 1) == 0: old_style.append(h)
        check('A stakes old style coins with the regular staker', ok and len(old_style) > 0, f'{len(old_style)} staked blocks')
        t = time.time()
        while time.time() - t < 60 and B.rpc('getblockcount') < H - 1: time.sleep(0.5)
        check('before H, B accepts old style staked blocks', B.rpc('getblockcount') >= H - 1 and B.rpc('getblockhash', H - 1) == A.rpc('getblockhash', H - 1))

        # From H: A's old style blocks are refused by B
        ok = step([A, B], lambda: A.rpc('getblockcount') >= H + 3, 300)
        time.sleep(3)
        check('A keeps making old style blocks past H (A has the rule off)', ok, str(A.rpc('getblockcount')))
        bh = B.rpc('getblockcount')
        hdr_ok = True
        try:
            st = B.rpc('getblockheader', A.rpc('getblockhash', H))
            hdr_ok = False
        except RuntimeError:
            pass
        chain_tips = B.rpc('getchaintips')
        invalid = [c for c in chain_tips if c['status'] == 'invalid']
        refused = open(f'{ROOT}/B/regtest/debug.log').read().count('only vault coins can stake')
        check('from H, B refuses old style staked blocks', bh == H - 1 and refused > 0, f'B at {bh}, refused {refused} times')

        # From H: vault staking on B goes on
        B.rpc('disconnectnode', f'127.0.0.1:{A.port}')
        B.rpc('startvaultstaking', [v['seed']])
        ok = step([B], lambda: B.rpc('getblockcount') >= H + 2, 600)
        blk = B.rpc('getblock', B.rpc('getblockhash', H), 2) if ok else None
        vault_spent = bool(blk) and blk['tx'][1]['vout'][1]['scriptPubKey'].get('address') == v['address'] and B.rpc('getvaultstakinginfo')['blocks_staked'] > 0
        check('from H, B accepts vault staked blocks and keeps going', ok and vault_spent, str(B.rpc('getblockcount')))
    finally:
        B.stop(); A.stop()
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
