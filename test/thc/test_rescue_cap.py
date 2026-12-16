#!/usr/bin/env python3
"""THC stall rescue rule and 300M cap check, on private regtest nodes.

Rescue: after the last proof of work block, a proof of work block is only valid 300 seconds after the
previous block, pays no reward, and the built in rescue miner makes one when the chain goes quiet.
Cap: block rewards shrink and stop once the snapshot plus all rewards reach the cap.
Uses mocktime, so nothing waits 5 real minutes.
"""
import json, os, shutil, subprocess, sys, time, urllib.request, base64

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail != '' else ''), flush=True)


class Node:
    def __init__(self, n, args):
        self.port = 19800 + n
        self.dd = f'/tmp/thc_rescue_{n}'
        shutil.rmtree(self.dd, ignore_errors=True); os.makedirs(self.dd)
        self.p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={self.dd}', f'-rpcport={self.port}', '-rpcuser=u', '-rpcpassword=p',
                                   '-server', '-listen=0', '-printtoconsole=0', '-staking=0', '-fallbackfee=0.01'] + args)
        for _ in range(120):
            try: self.rpc('getblockcount'); return
            except Exception: time.sleep(1)
        raise RuntimeError('node did not start')

    def rpc(self, method, *params, wallet=None):
        url = f'http://127.0.0.1:{self.port}/' + (f'wallet/{wallet}' if wallet else '')
        req = urllib.request.Request(url, json.dumps({'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Authorization': 'Basic ' + base64.b64encode(b'u:p').decode()})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=600).read())
        except urllib.error.HTTPError as e:
            r = json.loads(e.read())
        if r.get('error'): raise RuntimeError(r['error']['message'])
        return r['result']

    def stop(self):
        try: self.rpc('stop')
        except Exception: pass
        self.p.wait(timeout=120)


def coinbase_value(node, height):
    b = node.rpc('getblock', node.rpc('getblockhash', height), 2)
    return sum(o['value'] for o in b['tx'][0]['vout']), b


def try_generate(node, addr):
    try:
        node.rpc('generatetoaddress', 1, addr, 1_000_000)
        return None
    except Exception as e:
        return str(e)


def main():
    # ---------------- Cap ----------------
    a = Node(1, ['-thcmaxsupply=0'])  # read the normal regtest reward first
    a.rpc('createwallet', 'w'); addr = a.rpc('getnewaddress', wallet='w')
    a.rpc('generatetoaddress', 1, addr, 1_000_000)
    reward = coinbase_value(a, 1)[0]
    a.stop()
    cap_sats = int(round(reward * 1e8)) * 20 + 123_456_789   # 20 full rewards plus 1.23456789 THC
    a = Node(1, [f'-thcmaxsupply={cap_sats}', '-thcsnapshottotal=0'])
    a.rpc('createwallet', 'w'); addr = a.rpc('getnewaddress', wallet='w')
    a.rpc('generatetoaddress', 25, addr, 1_000_000)
    vals = [coinbase_value(a, h)[0] for h in range(1, 26)]
    check('cap: first 20 blocks pay the full reward', all(abs(v - reward) < 1e-8 for v in vals[:20]), vals[0])
    check('cap: block 21 pays only the room left', abs(vals[20] - 1.23456789) < 1e-8, vals[20])
    check('cap: blocks after the cap pay nothing', all(v == 0 for v in vals[21:]), vals[21:])
    total = sum(vals)
    check('cap: total rewards equal the cap exactly', int(round(total * 1e8)) == cap_sats, total)
    a.stop()

    # ---------------- Rescue rule ----------------
    LAST = 600
    common = [f'-thclastpowblock={LAST}', f'-thcrescueheight={LAST + 1}', '-thcrescuegap=300']
    n = Node(2, common + ['-rescuemine=0'])
    n.rpc('createwallet', 'w'); addr = n.rpc('getnewaddress', wallet='w')
    n.rpc('generatetoaddress', LAST, addr, 1_000_000)
    tip_time = n.rpc('getblock', n.rpc('getbestblockhash'))['time']
    n.rpc('setmocktime', tip_time + 100)
    err = try_generate(n, addr)
    check('rescue: proof of work block 100 s after the last block is refused', err is not None, (err or '')[:60])
    n.rpc('setmocktime', tip_time + 301)
    err = try_generate(n, addr)
    check('rescue: proof of work block 301 s after the last block is accepted', err is None and n.rpc('getblockcount') == LAST + 1, err)
    v, b = coinbase_value(n, LAST + 1)
    check('rescue: rescue block pays no reward', v == 0, v)
    # A second rescue right away is refused, then accepted after another 300 s.
    err = try_generate(n, addr)
    check('rescue: a second rescue block right away is refused', err is not None, (err or '')[:60])
    t2 = n.rpc('getblock', n.rpc('getbestblockhash'))['time']
    n.rpc('setmocktime', t2 + 300)
    err = try_generate(n, addr)
    check('rescue: next rescue block after another 300 s is accepted', err is None, err)
    # Restart: the chain with rescue blocks reloads and supply bookkeeping is rebuilt.
    n.stop()
    n = Node.__new__(Node); n.port = 19802; n.dd = '/tmp/thc_rescue_2'
    n.p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={n.dd}', f'-rpcport={n.port}', '-rpcuser=u', '-rpcpassword=p', '-server',
                            '-listen=0', '-printtoconsole=0', '-staking=0', '-rescuemine=1'] + common)
    for _ in range(120):
        try: n.rpc('getblockcount'); break
        except Exception: time.sleep(1)
    check('rescue: chain with rescue blocks reloads after restart', n.rpc('getblockcount') == LAST + 2, n.rpc('getblockcount'))
    # Built in rescue miner: set the clock 400 s past the tip and wait for it to act.
    t3 = n.rpc('getblock', n.rpc('getbestblockhash'))['time']
    n.rpc('setmocktime', t3 + 400)
    for _ in range(60):
        if n.rpc('getblockcount') >= LAST + 3: break
        time.sleep(1)
    h = n.rpc('getblockcount')
    check('rescue miner: makes a block on its own when the chain is quiet', h >= LAST + 3, h)
    if h >= LAST + 3:
        v, b = coinbase_value(n, LAST + 3)
        check('rescue miner: its block pays no reward', v == 0, v)
    # With mocktime frozen just after that block, the miner must stay idle.
    t4 = n.rpc('getblock', n.rpc('getbestblockhash'))['time']
    n.rpc('setmocktime', t4 + 60)
    time.sleep(6)
    check('rescue miner: idle while the last block is recent', n.rpc('getblockcount') == h, n.rpc('getblockcount'))
    n.stop()

    print(f'{sum(RESULTS)}/{len(RESULTS)} passed', flush=True)
    sys.exit(0 if all(RESULTS) else 1)


if __name__ == '__main__':
    main()
