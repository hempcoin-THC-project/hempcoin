#!/usr/bin/env python3
"""A brand new node syncs a chain that holds rescue blocks, over the network, with no help.

Found Jan 1 2027 on the Seedling testnet: a fresh node stalled at block 20,800 because block 21,057 is a rescue block
(proof of work allowed after the last PoW block once no block came for the rescue gap). The quick check on each batch
of headers (CheckPoSHeadersAreContinuous) refused every PoW header past the last PoW block, rescue or not, and marked
the sending peer as misbehaving. So every peer was refused and the node never got past the batch.

Checks
  Node A builds a chain: PoW blocks, then rescue blocks, each one gap apart.
  Node B starts empty, connects to A only, and reaches A's tip by itself.
  B did not log the 'invalid header received' refusal and did not ban A.
  A PoW header past the last PoW block that comes too soon (not a rescue) is still refused.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/work/hempcoin/build/bin/qtumd')
ROOT = '/tmp/thc_rescue_sync'
AUTH = base64.b64encode(b'u:p').decode()
LASTPOW, GAP, RESCUES = 20, 300, 6
results = []


class Node:
    def __init__(self, name, idx, mock):
        self.port, self.rpcport, self.dd = 19640 + idx * 2, 19641 + idx * 2, f'{ROOT}/{name}'
        os.makedirs(self.dd, exist_ok=True)
        self.p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={self.dd}', f'-port={self.port}', f'-rpcport={self.rpcport}',
                                   '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0', '-listen=1', '-bind=127.0.0.1',
                                   '-staking=0', '-rescuemine=0', f'-thclastpowblock={LASTPOW}', f'-thcrescueheight={LASTPOW + 1}',
                                   f'-thcrescuegap={GAP}', f'-mocktime={mock}', '-debug=net'])
        for _ in range(120):
            try: self.rpc('getblockcount'); return
            except Exception: time.sleep(0.5)
        raise RuntimeError(name + ' did not start')

    def rpc(self, method, *params):
        req = urllib.request.Request(f'http://127.0.0.1:{self.rpcport}', json.dumps({'jsonrpc': '1.0', 'id': 1, 'method': method, 'params': list(params)}).encode(),
                                     {'Content-Type': 'application/json', 'Authorization': 'Basic ' + AUTH})
        try: out = json.load(urllib.request.urlopen(req, timeout=300))
        except urllib.error.HTTPError as e: out = json.loads(e.read())
        if out.get('error'): raise RuntimeError(out['error']['message'])
        return out['result']

    def log_has(self, text):
        try: return text in open(f'{self.dd}/regtest/debug.log', errors='ignore').read()
        except FileNotFoundError: return False

    def stop(self):
        try: self.rpc('stop')
        except Exception: pass
        try: self.p.wait(timeout=120)
        except Exception: self.p.kill()


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    t0 = int(time.time())
    A = Node('A', 0, t0)
    B = None
    try:
        A.rpc('createwallet', 'w')
        addr = A.rpc('getnewaddress')
        A.rpc('generatetoaddress', LASTPOW, addr, 10_000_000)
        t = A.rpc('getblockheader', A.rpc('getbestblockhash'))['time']
        for _ in range(RESCUES):
            t += GAP + 5
            A.rpc('setmocktime', t)
            A.rpc('generatetoaddress', 1, addr, 10_000_000)
            t = A.rpc('getblockheader', A.rpc('getbestblockhash'))['time']
        top = A.rpc('getblockcount')
        pow_after = [h for h in range(LASTPOW + 1, top + 1)
                     if A.rpc('getblock', A.rpc('getblockhash', h)).get('flags', 'proof-of-work') == 'proof-of-work']
        check('A built a chain with rescue blocks past the last PoW block', top == LASTPOW + RESCUES and len(pow_after) == RESCUES,
              f'height {top}, PoW blocks past {LASTPOW}: {len(pow_after)}')

        B = Node('B', 1, t + 10)
        B.rpc('addnode', f'127.0.0.1:{A.port}', 'onetry')
        for _ in range(120):
            if B.rpc('getblockcount') >= top: break
            time.sleep(0.5)
        check('fresh node B syncs to A over the network by itself', B.rpc('getbestblockhash') == A.rpc('getbestblockhash'),
              f'B at {B.rpc("getblockcount")} of {top}')
        check('B did not refuse any header batch', not B.log_has('invalid header received'))
        check('B did not ban A', B.rpc('listbanned') == [] and len(B.rpc('getpeerinfo')) >= 1)

        # A PoW header past the last PoW block that is not a rescue (too soon after its parent) is still refused.
        A.rpc('setmocktime', t + 20)
        B.rpc('setmocktime', t + 20)
        try:
            A.rpc('generatetoaddress', 1, addr, 10_000_000); early = 'A made it'
        except RuntimeError as e:
            early = str(e)
        check('a PoW block past the last PoW block that comes too soon is still refused',
              A.rpc('getblockcount') == top and B.rpc('getblockcount') == top, early[:80])
    finally:
        if B: B.stop()
        A.stop()
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
