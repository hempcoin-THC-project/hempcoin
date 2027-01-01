#!/usr/bin/env python3
"""Audit B24-7: a rescue block that first arrives a little early is still accepted once its time comes.

Node A makes a rescue block. Node B's clock is behind, so B sees the header as too far in the future, several times
(as when several peers relay it). Before the fix every arrival counted toward the 3 rescue headers allowed per parent,
so B then refused the real rescue block for good and stayed stalled.

Checks
  B refuses the early header as time-too-new each time, not as anything permanent.
  When B's clock reaches the block time, B accepts the rescue block.
  A fourth distinct rescue header on the same parent is still refused (the spam limit stays).
"""
import base64, json, os, shutil, struct, subprocess, sys, time, urllib.request, hashlib

QTUMD = os.environ.get('HEMPCOIND', '/home/claude/qtum/build/bin/qtumd')
ROOT = '/tmp/thc_rescue_retry'
AUTH = base64.b64encode(b'u:p').decode()
LASTPOW, GAP = 20, 300
results = []


class Node:
    def __init__(self, name, idx, extra=()):
        self.port, self.rpcport, self.dd = 19600 + idx * 2, 19601 + idx * 2, f'{ROOT}/{name}'
        os.makedirs(self.dd, exist_ok=True)
        self.p = subprocess.Popen([QTUMD, '-regtest', f'-datadir={self.dd}', f'-port={self.port}', f'-rpcport={self.rpcport}',
                                   '-rpcuser=u', '-rpcpassword=p', '-server', '-printtoconsole=0', '-listen=1', '-bind=127.0.0.1',
                                   '-staking=0', '-rescuemine=0', f'-thclastpowblock={LASTPOW}', f'-thcrescueheight={LASTPOW + 1}',
                                   f'-thcrescuegap={GAP}'] + list(extra))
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

    def stop(self):
        try: self.rpc('stop')
        except Exception: pass
        self.p.wait(timeout=120)


def check(name, ok, detail=''):
    results.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (f'  ({detail})' if detail else ''), flush=True)


HEADER_FIXED = 4 + 32 + 32 + 4 + 4 + 4 + 32 + 32 + 36


def retime(raw, t):
    hdr = bytearray(raw[:HEADER_FIXED]); struct.pack_into('<I', hdr, 68, t)
    bits = struct.unpack_from('<I', hdr, 72)[0]; target = (bits & 0xffffff) << (8 * ((bits >> 24) - 3))
    for nonce in range(1 << 24):
        struct.pack_into('<I', hdr, 76, nonce)
        if int.from_bytes(hashlib.sha256(hashlib.sha256(bytes(hdr) + b'\x00').digest()).digest()[::-1], 'big') <= target:
            return bytes(hdr) + raw[HEADER_FIXED:]


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    A, B = Node('A', 0), Node('B', 1)
    try:
        A.rpc('createwallet', 'w')
        addr = A.rpc('getnewaddress')
        A.rpc('generatetoaddress', LASTPOW, addr, 10_000_000)
        for h in range(1, LASTPOW + 1):
            B.rpc('submitblock', A.rpc('getblock', A.rpc('getblockhash', h), 0))
        tip_t = A.rpc('getblockheader', A.rpc('getbestblockhash'))['time']
        check('setup: both nodes at the last proof of work block', B.rpc('getbestblockhash') == A.rpc('getbestblockhash'))

        A.rpc('setmocktime', tip_t + GAP + 5)
        rescue = A.rpc('generatetoaddress', 1, addr, 10_000_000)[0]
        raw = A.rpc('getblock', rescue, 0)
        hdr = A.rpc('getblockheader', rescue, False)
        check('A makes a rescue block after the gap', A.rpc('getblockcount') == LASTPOW + 1)

        B.rpc('setmocktime', tip_t + GAP + 5 - 120)   # B's clock two minutes behind
        reasons = []
        for _ in range(5):                            # the header arrives five times, too early each time
            try: B.rpc('submitheader', hdr); reasons.append('accepted')
            except RuntimeError as e: reasons.append(str(e))
        check('B refuses the early header as time-too-new each time', all('time-too-new' in r for r in reasons), reasons[-1][:60])

        B.rpc('setmocktime', tip_t + GAP + 10)
        r = B.rpc('submitblock', raw)
        check('when its time comes, B accepts the rescue block', r is None and B.rpc('getbestblockhash') == rescue, str(r))

        # The spam limit stays: three more distinct rescue headers on the same parent are fine, a fourth is refused.
        parent_raw = bytes.fromhex(raw)
        out = []
        for i in range(1, 5):
            alt = retime(parent_raw, tip_t + GAP + 5 + i)
            hx = alt[:HEADER_FIXED + 1].hex()
            try: B.rpc('submitheader', hx); out.append('ok')
            except RuntimeError as e: out.append(str(e))
        check('a fourth extra rescue header on the same parent is still refused',
              out[:2] == ['ok', 'ok'] and any('rescue-too-many-siblings' in o for o in out[2:]), str(out))
    finally:
        B.stop(); A.stop()
    fails = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(fails)}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
