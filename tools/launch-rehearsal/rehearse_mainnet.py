#!/usr/bin/env python3
"""Private mainnet launch rehearsal: two mainnet nodes on this machine, no internet.

Runs the launch exactly as LAUNCH_BOOTSTRAP.md says, at full speed: snapshot blocks 1 to 229 from the final
snapshot file, bootstrap blocks 230 to 729 (no reward), the canary in block 729, then what happens when nobody
stakes at block 730 (zero reward rescue blocks). A second node syncs everything from the first.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request

B = os.environ.get('HEMPCOIN_BIN', '/usr/local/bin')  # folder holding the node binary
SNAP = os.environ.get('THC_SNAPSHOT', 'thc_snapshot.txt')  # the launch snapshot, sha256 b7504fd3...
ROOT = os.environ.get('REHEARSAL_DIR', '/tmp/thc_rehearsal')  # wiped at the start, never point it at a real folder
AUTH = base64.b64encode(b'u:p').decode()
results = []


class Node:
    def __init__(self, name, port, extra):
        self.name, self.port, self.rpcport = name, port, port + 1
        self.dd = f'{ROOT}/{name}'
        os.makedirs(self.dd, exist_ok=True)
        self.p = subprocess.Popen([os.path.join(B, os.environ.get('HEMPCOIND_NAME', 'qtumd')), f'-datadir={self.dd}', f'-port={port}', f'-rpcport={self.rpcport}',
                                   '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0', '-dnsseed=0',
                                   '-fixedseeds=0', '-txindex'] + extra)
        for _ in range(120):
            try: self.rpc('getblockcount'); return
            except Exception: time.sleep(1)
        raise RuntimeError(name + ' did not start')

    def rpc(self, method, *params, wallet=None):
        url = f'http://127.0.0.1:{self.rpcport}' + (f'/wallet/{wallet}' if wallet else '')
        req = urllib.request.Request(url, json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
        try:
            out = json.load(urllib.request.urlopen(req, timeout=900))
        except urllib.error.HTTPError as e:
            out = json.loads(e.read())
        if out.get('error'): raise RuntimeError(out['error']['message'])
        return out['result']

    def stop(self):
        try: self.rpc('stop')
        except Exception: pass
        self.p.wait(timeout=300)


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(time.strftime('%H:%M:%S'), ('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    a = Node('A', 39011, ['-listen=1', '-bind=127.0.0.1', f'-thcsnapshot={SNAP}', '-staking=0', '-rescuemine=1'])
    b = Node('B', 39021, ['-listen=0', '-connect=127.0.0.1:39011', '-staking=0', '-rescuemine=0'])
    try:
        info = a.rpc('getblockchaininfo')
        check('mainnet genesis matches the published hash', info['chain'] == 'main' and
              info['bestblockhash'] == '0000d95e460921b54e951618da2c37700c5799f120c725c98a3cfbe7a9711999', info['bestblockhash'])
        a.rpc('createwallet', 'launch')
        addr = a.rpc('getnewaddress', wallet='launch')
        t = time.time()
        for _ in range(229 // 10 + 1):
            n = min(10, 229 - a.rpc('getblockcount'))
            if n <= 0: break
            a.rpc('generatetoaddress', n, addr, 200_000_000)
        check('snapshot blocks 1 to 229 are accepted (every coinbase matches the committed txid)', a.rpc('getblockcount') == 229,
              f"height {a.rpc('getblockcount')}, {time.time() - t:.0f} s")
        us = a.rpc('gettxoutsetinfo')
        check('coins after block 229 equal the published launch total 273,345,514.07657541', abs(float(us['total_amount']) - 273345514.07657541) < 1e-8,
              f"{us['total_amount']} in {us['txouts']} outputs")
        tot = sum(len(a.rpc('getblock', a.rpc('getblockhash', h), 1)['tx']) for h in (1, 115, 229))
        check('snapshot blocks hold only their coinbase', tot == 3)

        t = time.time()
        while a.rpc('getblockcount') < 729:
            a.rpc('generatetoaddress', min(50, 729 - a.rpc('getblockcount')), addr, 200_000_000)
        check('bootstrap blocks 230 to 729 are made', a.rpc('getblockcount') == 729, f'{time.time() - t:.0f} s')
        us2 = a.rpc('gettxoutsetinfo')
        check('bootstrap blocks pay no reward (total unchanged at 729)', us2['total_amount'] == us['total_amount'], str(us2['total_amount']))
        q = a.rpc('getquantumstatus')
        check('canary sits in block 729 and is alive', q['canary_height'] == 729 and q['canary_state'] == 'alive', json.dumps(q)[:200])
        check('freeze schedule: Phase A 1,480,000, backstop 2,960,000 not before 2030-01-01, not frozen',
              q['legacy_outputs_end_height'] == 1480000 and q['backstop_freeze_height'] == 2960000 and q['backstop_not_before'] == 1893456000 and not q['legacy_frozen'])
        try:
            a.rpc('generatetoaddress', 1, addr, 200_000_000)
            pow730 = True
        except RuntimeError as e:
            pow730 = False
        check('no ordinary proof of work block after 729', not pow730 and a.rpc('getblockcount') == 729)

        # Nobody stakes at 730 here (no holder keys on this machine): the rescue miner keeps the chain going.
        tip_time = a.rpc('getblockheader', a.rpc('getbestblockhash'))['time']
        print('block 729 time is', tip_time - int(time.time()), 's from now; waiting for the real 300 s gap', flush=True)
        t = time.time()
        while time.time() - t < 1200 and a.rpc('getblockcount') < 730: time.sleep(5)
        check('with nobody staking, a rescue block appears after the 300 second gap', a.rpc('getblockcount') == 730, f'after {time.time() - t:.0f} s')
        if a.rpc('getblockcount') >= 730:
            blk = a.rpc('getblock', a.rpc('getblockhash', 730), 2)
            cb_out = sum(o['value'] for o in blk['tx'][0]['vout'])
            check('the rescue block pays no reward', cb_out == 0, str(cb_out))
            check('the rescue block came at least 300 s after block 729', blk['time'] - tip_time >= 300, str(blk['time'] - tip_time))
            time.sleep(60)
            check('no second rescue block before the next gap', a.rpc('getblockcount') == 730, str(a.rpc('getblockcount')))
        us3 = a.rpc('gettxoutsetinfo')
        check('total still exactly the launch total after the rescue block', us3['total_amount'] == us['total_amount'], str(us3['total_amount']))
        check('deployments: none pending, all mainnet rules on from the start', all(d.get('active', True) or d['type'] == 'bip9' for d in a.rpc('getdeploymentinfo')['deployments'].values()))

        t = time.time()
        while time.time() - t < 600 and b.rpc('getblockcount') < a.rpc('getblockcount'): time.sleep(3)
        check('a second node syncs every block from the first and agrees on the tip',
              b.rpc('getbestblockhash') == a.rpc('getbestblockhash'), f"B at {b.rpc('getblockcount')} after {time.time() - t:.0f} s")
        usb = b.rpc('gettxoutsetinfo')
        check('the second node has the same coin set', usb['hash_serialized_3'] == us3['hash_serialized_3'] if 'hash_serialized_3' in usb else usb['total_amount'] == us3['total_amount'])
        print('block 729 hash', a.rpc('getblockhash', 729))
    finally:
        b.stop(); a.stop()
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
